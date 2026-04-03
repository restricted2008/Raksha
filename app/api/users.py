import logging
from flask import Blueprint, request, jsonify
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity
from ..extensions import db, limiter
from ..models import User
from ..models.permissions import UserRole, Role
from ..utils.validators import validate_phone, validate_aadhaar_format, sanitize_input
from ..utils.crypto import hash_aadhaar

logger = logging.getLogger(__name__)

users_bp = Blueprint('users', __name__)


@users_bp.route('/register', methods=['POST'])
@limiter.limit("10/minute")
def register_user():
    """Register new user with phone + Aadhaar OTP verification."""
    data = request.get_json(silent=True)
    if not data:
        return jsonify({'error': 'Invalid JSON'}), 400

    name = sanitize_input(data.get('name', ''))
    phone = data.get('phone', '').strip()
    aadhaar = data.get('aadhaar', '').strip()

    if not name or not phone:
        return jsonify({'error': 'Name and phone are required'}), 400

    if not validate_phone(phone):
        return jsonify({'error': 'Invalid Indian phone number'}), 400

    if User.query.filter_by(phone=phone).first():
        return jsonify({'error': 'Phone number already registered'}), 409

    aadhaar_hash = None
    if aadhaar:
        if not validate_aadhaar_format(aadhaar):
            return jsonify({'error': 'Invalid Aadhaar format (must be 12 digits)'}), 400
        try:
            aadhaar_hash = hash_aadhaar(aadhaar)
        except ValueError as e:
            logger.error(f"Aadhaar hashing failed: {e}")
            return jsonify({'error': 'Aadhaar verification service unavailable'}), 503

    user = User(name=name, phone=phone, aadhaar_hash=aadhaar_hash)
    db.session.add(user)
    db.session.flush()

    # Baseline role so permission-protected endpoints work after verification.
    db.session.add(UserRole(user_id=user.id, role=Role.USER, is_active=True, is_verified=True))
    db.session.commit()

    logger.info(f"New user registered: {phone[-4:].rjust(len(phone), '*')}")
    return jsonify({'message': 'User registered successfully', 'user': user.to_dict()}), 201


@users_bp.route('/profile', methods=['GET'])
@jwt_required()
def get_profile():
    """Get user profile."""
    user_id = get_jwt_identity()
    user = db.session.get(User, user_id)
    if not user or not user.is_active:
        return jsonify({'error': 'User not found'}), 404
    return jsonify(user.to_dict()), 200


@users_bp.route('/profile', methods=['PUT'])
@jwt_required()
def update_profile():
    """Update user profile."""
    user_id = get_jwt_identity()
    user = db.session.get(User, user_id)
    if not user or not user.is_active:
        return jsonify({'error': 'User not found'}), 404

    data = request.get_json(silent=True) or {}
    if 'name' in data:
        user.name = sanitize_input(data['name'])
    if 'phone' in data:
        new_phone = data['phone'].strip()
        if not validate_phone(new_phone):
            return jsonify({'error': 'Invalid phone number'}), 400
        existing = User.query.filter_by(phone=new_phone).first()
        if existing and existing.id != user_id:
            return jsonify({'error': 'Phone number already in use'}), 409
        user.phone = new_phone

    db.session.commit()
    return jsonify(user.to_dict()), 200


@users_bp.route('/verify-phone', methods=['POST'])
@limiter.limit("5/minute")
def verify_phone():
    """Verify phone via OTP and issue JWT."""
    data = request.get_json(silent=True) or {}
    phone = data.get('phone', '').strip()
    otp = data.get('otp', '').strip()

    if not phone or not otp:
        return jsonify({'error': 'Phone and OTP required'}), 400

    if not validate_phone(phone):
        return jsonify({'error': 'Invalid phone number'}), 400

    user = User.query.filter_by(phone=phone, is_active=True).first()
    if not user:
        return jsonify({'error': 'User not found'}), 404

    # Verify OTP against stored/sent OTP (via SMS gateway or cache)
    from ..services.sms_service import verify_otp_code
    if not verify_otp_code(phone, otp):
        logger.warning(f"Failed OTP verification attempt for phone: {phone[-4:].rjust(len(phone), '*')}")
        return jsonify({'error': 'Invalid or expired OTP'}), 401

    user.is_verified = True
    existing_role = UserRole.query.filter_by(
        user_id=user.id, role=Role.USER, is_active=True
    ).first()
    if not existing_role:
        db.session.add(UserRole(user_id=user.id, role=Role.USER, is_active=True, is_verified=True))
    db.session.commit()
    access_token = create_access_token(identity=str(user.id))
    return jsonify({'access_token': access_token, 'user': user.to_dict()}), 200


@users_bp.route('/account', methods=['DELETE'])
@jwt_required()
def deactivate_account():
    """Deactivate user account."""
    user_id = get_jwt_identity()
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404

    user.is_active = False
    db.session.commit()
    logger.info(f"Account deactivated: user_id={user.id}")
    return jsonify({'message': 'Account deactivated'}), 200
