import hmac
import hashlib
import logging
from functools import wraps
from flask import request, jsonify, current_app
from flask_jwt_extended import jwt_required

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
        from flask_jwt_extended import get_jwt_identity
        from ..models import User
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        if not user or not user.is_active:
            return jsonify({'error': 'User not found'}), 404
        if not getattr(user, 'is_admin', False):
            logger.warning(f"Non-admin user {user_id} attempted admin action on {request.path}")
            return jsonify({'error': 'Admin access required'}), 403
        return fn(*args, **kwargs)
    return wrapper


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
            # SECURITY WARNING: In production, token MUST be configured
            if current_app.config.get('FLASK_ENV') == 'production':
                logger.error("CRITICAL: EXOTEL_TOKEN not configured in production - rejecting request")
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
