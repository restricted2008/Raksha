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


def validate_exotel_signature(fn):
    """
    Validate Exotel HMAC-SHA256 webhook signature.
    Exotel signs requests with HMAC-SHA256 using the API token.
    """
    @wraps(fn)
    def wrapper(*args, **kwargs):
        signature = request.headers.get('X-Exotel-Signature', '')
        token = current_app.config.get('EXOTEL_TOKEN', '')

        if not token:
            # In production, token must be configured; skip validation in dev only
            logger.debug("Exotel token not configured, skipping signature validation")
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
