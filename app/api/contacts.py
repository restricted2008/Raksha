import logging
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from ..extensions import db, limiter
from ..models import EmergencyContact
from ..utils.validators import validate_phone, sanitize_input, validate_uuid
from ..utils.decorators import permission_required

logger = logging.getLogger(__name__)

contacts_bp = Blueprint('contacts', __name__)


@contacts_bp.route('', methods=['GET'])
@jwt_required()
@permission_required('contact_manage')
def list_contacts():
    """List emergency contacts for user."""
    user_id = get_jwt_identity()
    contacts = EmergencyContact.query.filter_by(user_id=user_id).all()
    return jsonify([c.to_dict() for c in contacts]), 200


@contacts_bp.route('', methods=['POST'])
@jwt_required()
@permission_required('contact_manage')
@limiter.limit("20/minute")
def add_contact():
    """Add emergency contact."""
    user_id = get_jwt_identity()
    data = request.get_json(silent=True) or {}

    name = sanitize_input(data.get('name', ''))
    phone = data.get('phone', '').strip()
    relationship = sanitize_input(data.get('relationship', ''))
    email = data.get('email', '').strip()
    is_primary = bool(data.get('is_primary', False))

    if not name or not phone:
        return jsonify({'error': 'Name and phone are required'}), 400

    if not validate_phone(phone):
        return jsonify({'error': 'Invalid phone number'}), 400

    existing_count = EmergencyContact.query.filter_by(user_id=user_id).count()
    if existing_count >= 5:
        return jsonify({'error': 'Maximum 5 emergency contacts allowed'}), 400

    if email:
        from ..utils.validators import validate_email
        if not validate_email(email):
            return jsonify({'error': 'Invalid email format'}), 400

    contact = EmergencyContact(
        user_id=user_id,
        name=name,
        phone=phone,
        relationship=relationship,
        email=email if email else None,
        is_primary=is_primary,
    )
    db.session.add(contact)
    db.session.commit()
    return jsonify(contact.to_dict()), 201


@contacts_bp.route('/<contact_id>', methods=['PUT'])
@jwt_required()
@permission_required('contact_manage')
def update_contact(contact_id):
    """Update emergency contact."""
    if not validate_uuid(contact_id):
        return jsonify({'error': 'Invalid contact ID format'}), 400

    user_id = get_jwt_identity()
    contact = EmergencyContact.query.filter_by(id=contact_id, user_id=user_id).first()
    if not contact:
        return jsonify({'error': 'Contact not found'}), 404

    data = request.get_json(silent=True) or {}
    if 'name' in data:
        contact.name = sanitize_input(data['name'])
    if 'phone' in data:
        if not validate_phone(data['phone']):
            return jsonify({'error': 'Invalid phone number'}), 400
        contact.phone = data['phone'].strip()
    if 'relationship' in data:
        contact.relationship = sanitize_input(data['relationship'])
    if 'email' in data:
        from ..utils.validators import validate_email
        email_val = data['email'].strip()
        if email_val and not validate_email(email_val):
            return jsonify({'error': 'Invalid email format'}), 400
        contact.email = email_val
    if 'is_primary' in data:
        contact.is_primary = bool(data['is_primary'])

    db.session.commit()
    return jsonify(contact.to_dict()), 200


@contacts_bp.route('/<contact_id>', methods=['DELETE'])
@jwt_required()
@permission_required('contact_manage')
def delete_contact(contact_id):
    """Remove emergency contact."""
    if not validate_uuid(contact_id):
        return jsonify({'error': 'Invalid contact ID format'}), 400

    user_id = get_jwt_identity()
    contact = EmergencyContact.query.filter_by(id=contact_id, user_id=user_id).first()
    if not contact:
        return jsonify({'error': 'Contact not found'}), 404

    db.session.delete(contact)
    db.session.commit()
    return jsonify({'message': 'Contact removed'}), 200
