import logging
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from ..extensions import db, limiter
from ..models import User
from ..models.permissions import Role, Permission, UserRole, ROLE_PERMISSIONS
from ..services.permissions_service import PermissionsService
from ..utils.validators import validate_uuid
from ..utils.decorators import permission_required, role_required
from ..utils.helpers import paginate_query

logger = logging.getLogger(__name__)

permissions_bp = Blueprint('permissions', __name__)


@permissions_bp.route('/roles', methods=['GET'])
@jwt_required()
def list_roles():
    """Get all available roles and their permissions."""
    summary = PermissionsService.get_role_permissions_summary()
    return jsonify({
        'roles': [
            {
                'name': role.value,
                'permissions': summary.get(role.value, []),
            }
            for role in Role
        ],
    }), 200


@permissions_bp.route('/my-roles', methods=['GET'])
@jwt_required()
def get_my_roles():
    """Get current user's roles and permissions."""
    user_id = get_jwt_identity()
    roles = PermissionsService.get_user_roles_with_details(user_id)
    permissions = list(UserRole.get_permissions(user_id))
    
    return jsonify({
        'user_id': user_id,
        'roles': roles,
        'permissions': [p.value for p in permissions],
        'is_admin': PermissionsService.is_admin(user_id),
        'is_volunteer': PermissionsService.is_volunteer(user_id),
        'is_ngo_partner': PermissionsService.is_ngo_partner(user_id),
        'is_verified_volunteer': PermissionsService.is_verified_volunteer(user_id),
        'is_verified_ngo_partner': PermissionsService.is_verified_ngo_partner(user_id),
    }), 200


@permissions_bp.route('/user/<user_id>/roles', methods=['GET'])
@permission_required('admin_users')
def get_user_roles(user_id):
    """Get a specific user's roles and permissions (admin only)."""
    if not validate_uuid(user_id):
        return jsonify({'error': 'Invalid user ID format'}), 400
    
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    roles = PermissionsService.get_user_roles_with_details(user_id)
    permissions = list(UserRole.get_permissions(user_id))
    
    return jsonify({
        'user_id': user_id,
        'user_phone': user.phone,
        'roles': roles,
        'permissions': [p.value for p in permissions],
        'is_admin': PermissionsService.is_admin(user_id),
    }), 200


@permissions_bp.route('/user/<user_id>/roles', methods=['POST'])
@permission_required('admin_users')
@limiter.limit("20/minute")
def assign_role(user_id):
    """Assign a role to a user (admin only)."""
    if not validate_uuid(user_id):
        return jsonify({'error': 'Invalid user ID format'}), 400
    
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    data = request.get_json(silent=True) or {}
    role_name = data.get('role')
    
    if not role_name:
        return jsonify({'error': 'Role is required'}), 400
    
    try:
        role = Role(role_name)
    except ValueError:
        return jsonify({
            'error': f'Invalid role: {role_name}',
            'valid_roles': [r.value for r in Role]
        }), 400
    
    current_user_id = get_jwt_identity()
    
    try:
        user_role = PermissionsService.assign_role(user_id, role, current_user_id)
        return jsonify({
            'message': f'Role {role.value} assigned successfully',
            'role': user_role.to_dict(),
        }), 201
    except Exception as e:
        logger.error(f"Error assigning role: {e}")
        return jsonify({'error': 'Failed to assign role'}), 500


@permissions_bp.route('/user/<user_id>/roles/<role_name>', methods=['DELETE'])
@permission_required('admin_users')
@limiter.limit("20/minute")
def revoke_role(user_id, role_name):
    """Revoke a role from a user (admin only)."""
    if not validate_uuid(user_id):
        return jsonify({'error': 'Invalid user ID format'}), 400
    
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    try:
        role = Role(role_name)
    except ValueError:
        return jsonify({
            'error': f'Invalid role: {role_name}',
            'valid_roles': [r.value for r in Role]
        }), 400
    
    if role == Role.ADMIN:
        return jsonify({'error': 'Cannot revoke admin role via this endpoint'}), 400
    
    current_user_id = get_jwt_identity()
    
    try:
        success = PermissionsService.revoke_role(user_id, role, current_user_id)
        if success:
            return jsonify({
                'message': f'Role {role.value} revoked successfully',
            }), 200
        else:
            return jsonify({'error': 'Role not found or already inactive'}), 404
    except Exception as e:
        logger.error(f"Error revoking role: {e}")
        return jsonify({'error': 'Failed to revoke role'}), 500


@permissions_bp.route('/user/<user_id>/roles/<role_name>/verify', methods=['PUT'])
@permission_required('admin_users')
@limiter.limit("20/minute")
def verify_role(user_id, role_name):
    """Verify a role for a user (admin only)."""
    if not validate_uuid(user_id):
        return jsonify({'error': 'Invalid user ID format'}), 400
    
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    try:
        role = Role(role_name)
    except ValueError:
        return jsonify({
            'error': f'Invalid role: {role_name}',
            'valid_roles': [r.value for r in Role]
        }), 400
    
    if role == Role.ADMIN:
        return jsonify({'error': 'Admin role is always verified'}), 400
    
    current_user_id = get_jwt_identity()
    
    try:
        success = PermissionsService.verify_role(user_id, role, current_user_id)
        if success:
            return jsonify({
                'message': f'Role {role.value} verified successfully',
            }), 200
        else:
            return jsonify({'error': 'Role not found'}), 404
    except Exception as e:
        logger.error(f"Error verifying role: {e}")
        return jsonify({'error': 'Failed to verify role'}), 500


@permissions_bp.route('/users/with-role/<role_name>', methods=['GET'])
@permission_required('admin_users')
def list_users_with_role(role_name):
    """List all users with a specific role (admin only)."""
    try:
        role = Role(role_name)
    except ValueError:
        return jsonify({
            'error': f'Invalid role: {role_name}',
            'valid_roles': [r.value for r in Role]
        }), 400
    
    try:
        page = int(request.args.get('page', 1))
        per_page = int(request.args.get('per_page', 20))
        if page < 1:
            page = 1
        if per_page < 1:
            per_page = 20
        per_page = min(per_page, 100)
    except (ValueError, TypeError):
        return jsonify({'error': 'Invalid pagination parameters'}), 400
    
    verified_only = request.args.get('verified', '').lower() == 'true'
    
    query = UserRole.query.filter_by(role=role, is_active=True)
    if verified_only:
        query = query.filter_by(is_verified=True)
    
    query = query.join(User).order_by(UserRole.created_at.desc())
    
    result = paginate_query(query, page, per_page)
    
    users_data = []
    for ur in result.get('items', []):
        user = db.session.get(User, ur.user_id)
        if user:
            users_data.append({
                'user': user.to_dict(),
                'user_role': ur.to_dict(),
            })
    
    result['items'] = users_data
    return jsonify(result), 200


@permissions_bp.route('/logs', methods=['GET'])
@permission_required('admin_dashboard')
def get_permission_logs():
    """Get permission audit logs (admin only)."""
    try:
        page = int(request.args.get('page', 1))
        per_page = int(request.args.get('per_page', 50))
        if page < 1:
            page = 1
        if per_page < 1:
            per_page = 50
        per_page = min(per_page, 100)
    except (ValueError, TypeError):
        return jsonify({'error': 'Invalid pagination parameters'}), 400
    
    from ..models.permissions import PermissionLog
    
    action = request.args.get('action')
    success = request.args.get('success')
    
    query = PermissionLog.query.order_by(PermissionLog.created_at.desc())
    
    if action:
        query = query.filter_by(action=action)
    if success is not None:
        query = query.filter_by(success=(success.lower() == 'true'))
    
    result = paginate_query(query, page, per_page)
    
    return jsonify(result), 200


@permissions_bp.route('/check', methods=['GET'])
@jwt_required()
def check_permission():
    """Check if current user has a specific permission."""
    user_id = get_jwt_identity()
    permission = request.args.get('permission')
    
    if not permission:
        return jsonify({'error': 'Permission parameter is required'}), 400
    
    try:
        perm = Permission(permission)
    except ValueError:
        return jsonify({
            'error': f'Invalid permission: {permission}',
            'valid_permissions': [p.value for p in Permission]
        }), 400
    
    has_permission = PermissionsService.check_permission(user_id, perm)
    
    return jsonify({
        'user_id': user_id,
        'permission': permission,
        'has_permission': has_permission,
    }), 200
