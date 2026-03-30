import logging
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required
from ..extensions import db, limiter
from ..models import NgoPartner, AlertLog, AlertChannel
from ..utils.validators import sanitize_input, validate_uuid
from ..utils.helpers import paginate_query
from ..utils.decorators import admin_required

logger = logging.getLogger(__name__)

ngo_bp = Blueprint('ngo', __name__)


@ngo_bp.route('/partners', methods=['GET'])
@jwt_required()
def list_partners():
    """List NGO partners."""
    partners = NgoPartner.query.order_by(NgoPartner.created_at.desc()).all()
    return jsonify([p.to_dict() for p in partners]), 200


@ngo_bp.route('/partners', methods=['POST'])
@jwt_required()
@limiter.limit("5/minute")
def register_partner():
    """Register new NGO partner (rate limited to prevent spam)."""
    data = request.get_json(silent=True) or {}
    name = sanitize_input(data.get('name', ''))
    email = data.get('email', '').strip().lower()
    phone = data.get('phone', '').strip()
    region = sanitize_input(data.get('region', ''))
    org_type = data.get('organization_type', 'ngo')

    if not name or not email:
        return jsonify({'error': 'Name and email are required'}), 400

    from ..utils.validators import validate_email
    if not validate_email(email):
        return jsonify({'error': 'Invalid email format'}), 400

    if NgoPartner.query.filter_by(email=email).first():
        return jsonify({'error': 'Email already registered'}), 409

    from ..models import OrganizationType
    try:
        org_type_enum = OrganizationType(org_type)
    except ValueError:
        org_type_enum = OrganizationType.NGO

    partner = NgoPartner(
        name=name, email=email, phone=phone, region=region, organization_type=org_type_enum
    )
    db.session.add(partner)
    db.session.commit()
    return jsonify(partner.to_dict()), 201


@ngo_bp.route('/partners/<partner_id>/verify', methods=['PUT'])
@admin_required
def verify_partner(partner_id):
    """Verify NGO partner (admin only)."""
    if not validate_uuid(partner_id):
        return jsonify({'error': 'Invalid partner ID format'}), 400

    partner = db.session.get(NgoPartner, partner_id)
    if not partner:
        return jsonify({'error': 'Partner not found'}), 404
    partner.is_verified = True
    db.session.commit()
    return jsonify(partner.to_dict()), 200


@ngo_bp.route('/alerts', methods=['GET'])
@jwt_required()
def get_ngo_alerts():
    """Get alerts for NGO partner."""
    try:
        page = int(request.args.get('page', 1))
        per_page = int(request.args.get('per_page', 20))
        if page < 1:
            page = 1
        if per_page < 1:
            per_page = 20
        per_page = min(per_page, 100)  # Cap at 100
    except (ValueError, TypeError):
        return jsonify({'error': 'Invalid pagination parameters'}), 400
    query = AlertLog.query.filter_by(channel=AlertChannel.EMAIL).order_by(AlertLog.created_at.desc())
    result = paginate_query(query, page, per_page)
    return jsonify(result), 200
