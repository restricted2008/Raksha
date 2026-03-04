import logging
import threading
from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from ..extensions import db, limiter
from ..models import Incident, User, TriggerType, IncidentStatus
from ..services.exotel_service import parse_webhook as parse_exotel
from ..services.kookoo_service import parse_webhook as parse_kookoo
from ..services.location_service import get_location_from_tower
from ..services.alert_service import dispatch_alerts
from ..services.abuse_detection_service import check_velocity, check_daily_volume
from ..utils.validators import validate_phone
from ..utils.decorators import validate_exotel_signature
import hmac as hmac_mod

logger = logging.getLogger(__name__)

sos_bp = Blueprint('sos', __name__)


def _process_sos_async(app, incident_id, phone):
    """Process SOS in background thread to meet <1s response requirement."""
    with app.app_context():
        try:
            dispatch_alerts(incident_id)
            check_velocity(phone)
            check_daily_volume(phone)
        except Exception as e:
            logger.error(f"Background SOS processing error for incident {incident_id}: {e}")


@sos_bp.route('', methods=['POST'])
@limiter.limit("100/minute")
@validate_exotel_signature
def receive_sos():
    """Receive Exotel missed call webhook. Must respond within 1 second."""
    try:
        data = request.form.to_dict() if request.form else request.get_json(silent=True) or {}
        caller_info = parse_exotel(data)

        if not caller_info or not caller_info.get('phone'):
            logger.warning("SOS webhook received with no caller number")
            return jsonify({'status': 'error', 'message': 'Missing caller number'}), 400

        phone = caller_info['phone']
        cell_tower_id = caller_info.get('cell_tower_id', '')

        if not validate_phone(phone):
            logger.warning(f"Invalid phone number in SOS: {phone[-4:].rjust(len(phone), '*')}")
            return jsonify({'status': 'error', 'message': 'Invalid phone number'}), 400

        location_info = get_location_from_tower(cell_tower_id)
        user = User.query.filter_by(phone=phone, is_active=True).first()

        incident = Incident(
            user_id=user.id if user else None,
            source_phone=phone,
            trigger_type=TriggerType.MISSED_CALL,
            status=IncidentStatus.ACTIVE,
            cell_tower_id=cell_tower_id,
            location_zone=location_info.get('zone', 'Unknown Area'),
            latitude=location_info.get('latitude'),
            longitude=location_info.get('longitude'),
        )
        db.session.add(incident)
        db.session.commit()

        incident_id = incident.id
        logger.info(f"SOS incident created: {incident_id} from phone: {phone[-4:].rjust(len(phone), '*')}")

        app = current_app._get_current_object()
        thread = threading.Thread(target=_process_sos_async, args=(app, incident_id, phone), daemon=True)
        thread.start()

        return jsonify({'status': 'ok', 'incident_id': incident_id}), 200

    except Exception as e:
        logger.error(f"SOS endpoint error: {e}")
        return jsonify({'status': 'error', 'message': 'Internal error'}), 500


@sos_bp.route('/kookoo', methods=['POST'])
@limiter.limit("100/minute")
def receive_sos_kookoo():
    """KooKoo fallback webhook with API key validation."""
    # Validate KooKoo API key in request
    from flask import current_app as _app
    kookoo_key = _app.config.get('KOOKOO_API_KEY', '')
    request_key = request.args.get('api_key', '') or request.form.get('api_key', '')
    if kookoo_key and not hmac_mod.compare_digest(kookoo_key, request_key):
        logger.warning("Invalid KooKoo webhook API key")
        return jsonify({'status': 'error', 'message': 'Unauthorized'}), 401
    try:
        data = request.form.to_dict() if request.form else request.get_json(silent=True) or {}
        caller_info = parse_kookoo(data)

        if not caller_info or not caller_info.get('phone'):
            return jsonify({'status': 'error', 'message': 'Missing caller number'}), 400

        phone = caller_info['phone']
        cell_tower_id = caller_info.get('cell_tower_id', '')
        location_info = get_location_from_tower(cell_tower_id)

        user = User.query.filter_by(phone=phone, is_active=True).first()

        incident = Incident(
            user_id=user.id if user else None,
            source_phone=phone,
            trigger_type=TriggerType.MISSED_CALL,
            status=IncidentStatus.ACTIVE,
            cell_tower_id=cell_tower_id,
            location_zone=location_info.get('zone', 'Unknown Area'),
            latitude=location_info.get('latitude'),
            longitude=location_info.get('longitude'),
        )
        db.session.add(incident)
        db.session.commit()

        incident_id = incident.id
        app = current_app._get_current_object()
        thread = threading.Thread(target=_process_sos_async, args=(app, incident_id, phone), daemon=True)
        thread.start()

        return jsonify({'status': 'ok', 'incident_id': incident_id}), 200

    except Exception as e:
        logger.error(f"KooKoo SOS endpoint error: {e}")
        return jsonify({'status': 'error', 'message': 'Internal error'}), 500


@sos_bp.route('/status/<incident_id>', methods=['GET'])
@jwt_required()
@limiter.limit("60/minute")
def get_incident_status(incident_id):
    """Get incident status (authenticated users only)."""
    from ..utils.validators import validate_uuid
    if not validate_uuid(incident_id):
        return jsonify({'error': 'Invalid incident ID'}), 400
    incident = Incident.query.get(incident_id)
    if not incident:
        return jsonify({'error': 'Incident not found'}), 404
    # Only allow the incident owner or admin to view
    user_id = get_jwt_identity()
    if incident.user_id and incident.user_id != str(user_id):
        return jsonify({'error': 'Access denied'}), 403
    return jsonify(incident.to_dict()), 200
