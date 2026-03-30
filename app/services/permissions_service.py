import logging
from typing import Optional, Set
from flask import request, has_request_context
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request
from ..extensions import db
from ..models.permissions import Role, Permission, UserRole, PermissionLog, ROLE_PERMISSIONS

logger = logging.getLogger(__name__)


class PermissionsService:
    @staticmethod
    def check_permission(user_id: str, permission: Permission) -> bool:
        if not user_id:
            return False
        user_permissions = UserRole.get_permissions(user_id)
        return permission in user_permissions

    @staticmethod
    def check_role(user_id: str, role: Role) -> bool:
        if not user_id:
            return False
        return UserRole.has_role(user_id, role)

    @staticmethod
    def check_any_role(user_id: str, roles: list[Role]) -> bool:
        if not user_id:
            return False
        for role in roles:
            if UserRole.has_role(user_id, role):
                return True
        return False

    @staticmethod
    def check_all_permissions(user_id: str, permissions: list[Permission]) -> bool:
        if not user_id:
            return False
        user_permissions = UserRole.get_permissions(user_id)
        return all(p in user_permissions for p in permissions)

    @staticmethod
    def is_admin(user_id: str) -> bool:
        return PermissionsService.check_role(user_id, Role.ADMIN)

    @staticmethod
    def is_volunteer(user_id: str) -> bool:
        return PermissionsService.check_role(user_id, Role.VOLUNTEER)

    @staticmethod
    def is_ngo_partner(user_id: str) -> bool:
        return PermissionsService.check_role(user_id, Role.NGO_PARTNER)

    @staticmethod
    def is_verified_volunteer(user_id: str) -> bool:
        if not user_id:
            return False
        volunteer_role = UserRole.query.filter_by(
            user_id=user_id, role=Role.VOLUNTEER, is_active=True, is_verified=True
        ).first()
        return volunteer_role is not None

    @staticmethod
    def is_verified_ngo_partner(user_id: str) -> bool:
        if not user_id:
            return False
        ngo_role = UserRole.query.filter_by(
            user_id=user_id, role=Role.NGO_PARTNER, is_active=True, is_verified=True
        ).first()
        return ngo_role is not None

    @staticmethod
    def get_user_roles_with_details(user_id: str) -> list[dict]:
        roles = UserRole.get_user_roles(user_id)
        return [r.to_dict() for r in roles]

    @staticmethod
    def assign_role(user_id: str, role: Role, assigned_by: Optional[str] = None) -> UserRole:
        existing = UserRole.query.filter_by(user_id=user_id, role=role, is_active=True).first()
        if existing:
            return existing

        user_role = UserRole(
            user_id=user_id,
            role=role,
            is_verified=(role == Role.ADMIN),
        )
        if user_role.is_verified and assigned_by:
            user_role.verified_by = assigned_by
            from datetime import datetime, timezone
            user_role.verified_at = datetime.now(timezone.utc)

        db.session.add(user_role)
        db.session.commit()

        PermissionsService.log_permission(
            user_id=assigned_by or user_id,
            action='assign_role',
            resource_type='user_role',
            resource_id=user_role.id,
            permission_required=f'role:{role.value}',
            success=True,
            details=f'Assigned role {role.value} to user {user_id}'
        )

        return user_role

    @staticmethod
    def revoke_role(user_id: str, role: Role, revoked_by: Optional[str] = None) -> bool:
        user_role = UserRole.query.filter_by(user_id=user_id, role=role, is_active=True).first()
        if not user_role:
            return False

        user_role.is_active = False
        db.session.commit()

        PermissionsService.log_permission(
            user_id=revoked_by or user_id,
            action='revoke_role',
            resource_type='user_role',
            resource_id=user_role.id,
            permission_required=f'role:{role.value}',
            success=True,
            details=f'Revoked role {role.value} from user {user_id}'
        )

        return True

    @staticmethod
    def verify_role(user_id: str, role: Role, verified_by: str) -> bool:
        user_role = UserRole.query.filter_by(user_id=user_id, role=role, is_active=True).first()
        if not user_role:
            return False

        from datetime import datetime, timezone
        user_role.is_verified = True
        user_role.verified_by = verified_by
        user_role.verified_at = datetime.now(timezone.utc)
        db.session.commit()

        PermissionsService.log_permission(
            user_id=verified_by,
            action='verify_role',
            resource_type='user_role',
            resource_id=user_role.id,
            permission_required=f'role:{role.value}',
            success=True,
            details=f'Verified role {role.value} for user {user_id}'
        )

        return True

    @staticmethod
    def log_permission(
        user_id: str,
        action: str,
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None,
        permission_required: Optional[str] = None,
        success: bool = True,
        details: Optional[str] = None,
    ):
        try:
            ip_address = None
            user_agent = None
            if has_request_context():
                ip_address = request.remote_addr
                user_agent = request.headers.get('User-Agent', '')[:500]

            log = PermissionLog(
                user_id=user_id,
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                permission_required=permission_required,
                success=success,
                ip_address=ip_address,
                user_agent=user_agent,
                details=details,
            )
            db.session.add(log)
            db.session.commit()
        except Exception as e:
            logger.error(f"Failed to log permission: {e}")

    @staticmethod
    def check_ownership(user_id: str, resource_user_id: str) -> bool:
        if PermissionsService.is_admin(user_id):
            return True
        return user_id == resource_user_id

    @staticmethod
    def get_role_permissions_summary() -> dict:
        return {
            role.value: [perm.value for perm in perms]
            for role, perms in ROLE_PERMISSIONS.items()
        }
