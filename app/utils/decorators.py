import hmac
import hashlib
import logging
import base64
from urllib.parse import urlparse, urlunparse
from functools import wraps
from typing import List, Union
from flask import request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from ..extensions import db
from .runtime import is_live_mode

logger = logging.getLogger(__name__)


def require_jwt(fn):
    """Alias for jwt_required decorator."""
    @wraps(fn)
    @jwt_required()
    def wrapper(*args, **kwargs):
        return fn(*args, **kwargs)
    return wrapper


def admin_required(fn):
    """
    Restrict endpoint to admin users only.
    Checks is_admin flag on User model after JWT validation.
    """
    @wraps(fn)
    @jwt_required()
    def wrapper(*args, **kwargs):
        from ..models import User
        user_id = get_jwt_identity()
        user = db.session.get(User, user_id)
        if not user or not user.is_active:
            return jsonify({'error': 'User not found'}), 404
        if not getattr(user, 'is_admin', False):
            logger.warning(f"Non-admin user {user_id} attempted admin action on {request.path}")
            return jsonify({'error': 'Admin access required'}), 403
        return fn(*args, **kwargs)
    return wrapper


def permission_required(permission: Union[str, List[str]], require_all: bool = False):
    """
    Decorator to check if user has required permission(s).

    Args:
        permission: Single permission string or list of permissions
        require_all: If True, user must have all permissions; if False, any one is enough

    Usage:
        @permission_required('sos_view_own')
        @permission_required(['admin_users', 'admin_dashboard'], require_all=True)
    """
    def decorator(fn):
        @wraps(fn)
        @jwt_required()
        def wrapper(*args, **kwargs):
            from ..models import User
            from ..models.permissions import Permission
            from ..services.permissions_service import PermissionsService

            user_id = get_jwt_identity()
            user = db.session.get(User, user_id)

            if not user or not user.is_active:
                return jsonify({'error': 'User not found'}), 404

            perms_to_check = [permission] if isinstance(permission, str) else permission

            has_permission = False
            if require_all:
                has_permission = PermissionsService.check_all_permissions(
                    user_id,
                    [Permission(p) for p in perms_to_check]
                )
            else:
                for perm in perms_to_check:
                    if PermissionsService.check_permission(user_id, Permission(perm)):
                        has_permission = True
                        break

            if not has_permission:
                perm_str = ', '.join(perms_to_check)
                logger.warning(
                    f"User {user_id} denied access to {request.path} - "
                    f"missing permission(s): {perm_str}"
                )
                PermissionsService.log_permission(
                    user_id=user_id,
                    action=f'denied_{fn.__name__}',
                    resource_type='endpoint',
                    permission_required=perm_str,
                    success=False,
                    details=f'Access denied to {request.path}'
                )
                return jsonify({
                    'error': 'Permission denied',
                    'required': perms_to_check
                }), 403

            PermissionsService.log_permission(
                user_id=user_id,
                action=f'accessed_{fn.__name__}',
                resource_type='endpoint',
                permission_required=', '.join(perms_to_check),
                success=True,
                details=f'Access granted to {request.path}'
            )

            return fn(*args, **kwargs)
        return wrapper
    return decorator


def role_required(role: Union[str, List[str]], require_all: bool = False, require_verified: bool = False):
    """
    Decorator to check if user has required role(s).

    Args:
        role: Single role string or list of roles
        require_all: If True, user must have all roles; if False, any one is enough
        require_verified: If True, role must be verified

    Usage:
        @role_required('volunteer')
        @role_required(['admin', 'volunteer'], require_verified=True)
    """
    def decorator(fn):
        @wraps(fn)
        @jwt_required()
        def wrapper(*args, **kwargs):
            from ..models import User
            from ..models.permissions import Role, UserRole
            from ..services.permissions_service import PermissionsService

            user_id = get_jwt_identity()
            user = db.session.get(User, user_id)

            if not user or not user.is_active:
                return jsonify({'error': 'User not found'}), 404

            roles_to_check = [role] if isinstance(role, str) else role

            has_role_result = False
            for r in roles_to_check:
                role_enum = Role(r)
                if require_verified:
                    if PermissionsService.check_role(user_id, role_enum):
                        user_role = UserRole.query.filter_by(
                            user_id=user_id, role=role_enum, is_active=True, is_verified=True
                        ).first()
                        if user_role:
                            has_role_result = True
                            break
                else:
                    if PermissionsService.check_role(user_id, role_enum):
                        has_role_result = True
                        break

            if require_all and len(roles_to_check) > 1:
                has_role_result = all(
                    PermissionsService.check_role(user_id, Role(r))
                    for r in roles_to_check
                )

            if not has_role_result:
                role_str = ', '.join(roles_to_check)
                logger.warning(
                    f"User {user_id} denied access to {request.path} - "
                    f"missing role(s): {role_str}"
                )
                PermissionsService.log_permission(
                    user_id=user_id,
                    action=f'denied_{fn.__name__}',
                    resource_type='endpoint',
                    permission_required=f'role:{role_str}',
                    success=False,
                    details=f'Access denied to {request.path}'
                )
                return jsonify({
                    'error': 'Role required',
                    'required_roles': roles_to_check
                }), 403

            return fn(*args, **kwargs)
        return wrapper
    return decorator


def owner_or_admin_required(get_resource_owner_id):
    """
    Decorator factory for owner or admin access control.

    Args:
        get_resource_owner_id: Function that takes request args/kwargs and returns owner user_id

    Usage:
        @owner_or_admin_required(lambda args: args.get('incident').user_id)
        def update_incident(incident_id):
            ...
    """
    def decorator(fn):
        @wraps(fn)
        @jwt_required()
        def wrapper(*args, **kwargs):
            from ..models import User
            from ..services.permissions_service import PermissionsService

            user_id = get_jwt_identity()
            user = db.session.get(User, user_id)

            if not user or not user.is_active:
                return jsonify({'error': 'User not found'}), 404

            if PermissionsService.is_admin(user_id):
                return fn(*args, **kwargs)

            try:
                owner_id = get_resource_owner_id(kwargs, request)
                if owner_id and str(owner_id) == str(user_id):
                    return fn(*args, **kwargs)
            except Exception as e:
                logger.error(f"Error checking ownership: {e}")

            logger.warning(f"User {user_id} denied access to {request.path} - not owner or admin")
            return jsonify({'error': 'Access denied'}), 403
        return wrapper
    return decorator


def validate_exotel_signature(fn):
    """
    Validate Exotel HMAC-SHA256 webhook signature.
    Exotel signs requests with HMAC-SHA256 using the API token.
    SECURITY: In production, EXOTEL_TOKEN MUST be configured.
    """
    @wraps(fn)
    def wrapper(*args, **kwargs):
        signature = request.headers.get('X-Exotel-Signature', '')
        token = current_app.config.get('EXOTEL_TOKEN', '')

        if not token:
            # SECURITY WARNING: In any live deployment, token MUST be configured
            if is_live_mode():
                logger.error("CRITICAL: EXOTEL_TOKEN not configured in live mode - rejecting request")
                return jsonify({'error': 'Webhook authentication not configured'}), 503
            logger.warning("EXOTEL_TOKEN not configured - signature validation skipped (dev mode only)")
            return fn(*args, **kwargs)

        if not signature:
            logger.warning("Missing Exotel webhook signature header")
            return jsonify({'error': 'Missing signature'}), 401

        body = request.get_data()
        expected = hmac.new(token.encode(), body, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, expected):
            logger.warning("Invalid Exotel webhook signature")
            return jsonify({'error': 'Invalid signature'}), 401

        return fn(*args, **kwargs)
    return wrapper


def validate_twilio_signature(fn):
    """
    Validate Twilio webhook signature.
    Twilio computes HMAC-SHA1 over URL + sorted form params, base64 encoded.
    """
    @wraps(fn)
    def wrapper(*args, **kwargs):
        signature = request.headers.get('X-Twilio-Signature', '')
        token = current_app.config.get('TWILIO_AUTH_TOKEN', '')

        if not token:
            if is_live_mode():
                logger.error("CRITICAL: TWILIO_AUTH_TOKEN not configured in live mode - rejecting request")
                return jsonify({'error': 'Webhook authentication not configured'}), 503
            logger.warning("TWILIO_AUTH_TOKEN not configured - signature validation skipped (dev mode only)")
            return fn(*args, **kwargs)

        if not signature:
            logger.warning("Missing Twilio webhook signature header")
            return jsonify({'error': 'Missing signature'}), 401

        # Build externally visible URL for signature validation.
        # BASE_URL can be set in reverse-proxy/container environments (Azure Container Apps, Docker ingress).
        base_url = str(current_app.config.get('BASE_URL', '')).strip().rstrip('/')
        if base_url:
            parsed = urlparse(request.url)
            request_url = f"{base_url}{parsed.path}"
            if parsed.query:
                request_url = f"{request_url}?{parsed.query}"
        else:
            request_url = request.url

        params = request.form.to_dict(flat=True) if request.form else {}
        data = request.get_json(silent=True)
        if isinstance(data, dict):
            for k, v in data.items():
                if k not in params:
                    params[k] = '' if v is None else str(v)

        expected_payload = request_url + ''.join(f'{k}{params[k]}' for k in sorted(params))
        digest = hmac.new(token.encode(), expected_payload.encode(), hashlib.sha1).digest()
        expected_signature = base64.b64encode(digest).decode()

        if not hmac.compare_digest(signature, expected_signature):
            # Fallback: try normalizing URL by removing explicit default port.
            parsed_url = urlparse(request_url)
            host = parsed_url.netloc.replace(':80', '').replace(':443', '')
            normalized_url = urlunparse((
                parsed_url.scheme,
                host,
                parsed_url.path,
                parsed_url.params,
                parsed_url.query,
                parsed_url.fragment,
            ))
            normalized_payload = normalized_url + ''.join(f'{k}{params[k]}' for k in sorted(params))
            normalized_digest = hmac.new(
                token.encode(), normalized_payload.encode(), hashlib.sha1
            ).digest()
            normalized_signature = base64.b64encode(normalized_digest).decode()

            if not hmac.compare_digest(signature, normalized_signature):
                logger.warning("Invalid Twilio webhook signature")
                return jsonify({'error': 'Invalid signature'}), 401

        return fn(*args, **kwargs)
    return wrapper
