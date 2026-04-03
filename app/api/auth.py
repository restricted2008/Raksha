"""
RAKSHA Authentication API.
OTP-based authentication with MSG91/Textlocal.
"""
import logging
from flask import Blueprint, request, jsonify
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity
from ..extensions import db, limiter
from ..models import User
from ..models.permissions import UserRole, Role
from ..services.sms_service import generate_and_send_otp, verify_otp_code
from ..utils.validators import validate_phone

logger = logging.getLogger(__name__)

auth_bp = Blueprint('auth', __name__)


@auth_bp.route('/send-otp', methods=['POST'])
@limiter.limit("5/minute")
def send_otp():
    """
    Send OTP to phone number for authentication.

    Request:  { "phone": "+919876543210" }
    Response: { "success": true, "message": "OTP sent successfully" }
    """
    data = request.get_json(silent=True) or {}
    phone = data.get('phone', '').strip()

    if not phone:
        return jsonify({'success': False, 'error': 'Phone number required'}), 400

    if not validate_phone(phone):
        return jsonify({'success': False, 'error': 'Invalid Indian phone number'}), 400

    result = generate_and_send_otp(phone)

    if result.get('success'):
        logger.info(f"OTP sent to {phone[-4:].rjust(len(phone), '*')}")
        return jsonify({
            'success': True,
            'message': 'OTP sent successfully',
            'expires_in': 300,
        }), 200
    else:
        logger.error(f"Failed to send OTP to {phone[-4:].rjust(len(phone), '*')}")
        return jsonify({
            'success': False,
            'error': 'Failed to send OTP. Please try again.',
        }), 500


@auth_bp.route('/verify-otp', methods=['POST'])
@limiter.limit("10/minute")
def verify_otp():
    """
    Verify OTP and return JWT token.
    Creates user if not exists (auto-registration).

    Request:
    {
        "phone": "+919876543210",
        "otp": "123456",
        "name": "Jane Doe",     # Required for new users
        "fcm_token": "...",     # Optional
        "platform": "android"  # Optional: android/ios/web
    }
    """
    data = request.get_json(silent=True) or {}
    phone = data.get('phone', '').strip()
    otp = data.get('otp', '').strip()
    name = data.get('name', '').strip()
    fcm_token = data.get('fcm_token')
    platform = data.get('platform', 'android')

    if not phone or not otp:
        return jsonify({'success': False, 'error': 'Phone and OTP are required'}), 400

    if not validate_phone(phone):
        return jsonify({'success': False, 'error': 'Invalid phone number'}), 400

    if not verify_otp_code(phone, otp):
        logger.warning(f"Invalid OTP attempt for {phone[-4:].rjust(len(phone), '*')}")
        return jsonify({'success': False, 'error': 'Invalid or expired OTP'}), 401

    user = User.query.filter_by(phone=phone).first()
    is_new_user = False

    if not user:
        if not name:
            return jsonify({
                'success': False,
                'error': 'Name required for registration',
                'requires_registration': True,
            }), 400

        user = User(
            name=name,
            phone=phone,
            is_verified=True,
            fcm_token=fcm_token,
            fcm_platform=platform,
        )
        db.session.add(user)
        db.session.flush()
        is_new_user = True
        logger.info(f"New user registered: {phone[-4:].rjust(len(phone), '*')}")
    else:
        user.is_verified = True
        if fcm_token:
            user.fcm_token = fcm_token
            user.fcm_platform = platform

    # Ensure every authenticated user has baseline USER permissions.
    existing_role = UserRole.query.filter_by(
        user_id=user.id, role=Role.USER, is_active=True
    ).first()
    if not existing_role:
        db.session.add(UserRole(user_id=user.id, role=Role.USER, is_active=True, is_verified=True))

    db.session.commit()

    access_token = create_access_token(identity=str(user.id))
    logger.info(f"User authenticated: {user.id}")

    return jsonify({
        'success': True,
        'access_token': access_token,
        'user': user.to_dict(),
        'is_new_user': is_new_user,
    }), 200


@auth_bp.route('/refresh-token', methods=['POST'])
@jwt_required()
def refresh_token():
    """Refresh JWT token."""
    user_id = get_jwt_identity()
    user = db.session.get(User, user_id)

    if not user or not user.is_active:
        return jsonify({'success': False, 'error': 'User not found or inactive'}), 401

    new_token = create_access_token(identity=str(user.id))
    return jsonify({'success': True, 'access_token': new_token}), 200


@auth_bp.route('/device-token', methods=['POST'])
@jwt_required()
@limiter.limit("20/minute")
def register_device_token():
    """
    Register or update FCM token for push notifications.

    Request: { "fcm_token": "...", "platform": "android" }
    """
    user_id = get_jwt_identity()
    user = db.session.get(User, user_id)

    if not user or not user.is_active:
        return jsonify({'success': False, 'error': 'User not found'}), 404

    data = request.get_json(silent=True) or {}
    fcm_token = data.get('fcm_token')
    platform = data.get('platform', 'android')

    if not fcm_token:
        return jsonify({'success': False, 'error': 'FCM token required'}), 400

    user.fcm_token = fcm_token
    user.fcm_platform = platform
    db.session.commit()

    logger.info(f"FCM token updated for user {user_id}")
    return jsonify({'success': True, 'message': 'Device token registered'}), 200


@auth_bp.route('/location', methods=['POST'])
@jwt_required()
@limiter.limit("60/minute")
def update_location():
    """
    Update user's last known location (for volunteer matching).

    Request: { "latitude": 28.6139, "longitude": 77.2090 }
    """
    from datetime import datetime, timezone

    user_id = get_jwt_identity()
    user = db.session.get(User, user_id)

    if not user or not user.is_active:
        return jsonify({'success': False, 'error': 'User not found'}), 404

    data = request.get_json(silent=True) or {}
    latitude = data.get('latitude')
    longitude = data.get('longitude')

    if latitude is None or longitude is None:
        return jsonify({'success': False, 'error': 'Latitude and longitude required'}), 400

    try:
        user.last_known_latitude = float(latitude)
        user.last_known_longitude = float(longitude)
        user.last_location_update = datetime.now(timezone.utc)
        db.session.commit()
        return jsonify({'success': True, 'message': 'Location updated'}), 200
    except (TypeError, ValueError):
        return jsonify({'success': False, 'error': 'Invalid coordinates'}), 400


@auth_bp.route('/logout', methods=['POST'])
@jwt_required()
def logout():
    """Logout user — clears FCM token."""
    user_id = get_jwt_identity()
    user = db.session.get(User, user_id)

    if user:
        user.fcm_token = None
        user.fcm_platform = None
        db.session.commit()
        logger.info(f"User logged out: {user_id}")

    return jsonify({'success': True, 'message': 'Logged out successfully'}), 200
