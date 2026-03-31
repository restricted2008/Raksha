import logging
import threading
import hashlib
import time
from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from ..extensions import db, limiter
from ..models import Incident, User, TriggerType, IncidentStatus
from ..services.exotel_service import parse_webhook as parse_exotel
from ..services.kookoo_service import parse_webhook as parse_kookoo
from ..services.location_service import get_location_from_tower
from ..services.alert_service import dispatch_alerts
from ..services.abuse_detection_service import check_velocity, check_daily_volume
from ..services.permissions_service import PermissionsService
from ..utils.validators import validate_phone
from ..utils.decorators import validate_exotel_signature, permission_required
import hmac as hmac_mod

logger = logging.getLogger(__name__)

sos_bp = Blueprint('sos', __name__)

# ── Idempotency: prevent duplicate SOS from the same call ──
_IDEMPOTENCY_PREFIX = 'raksha:sos:idem:'
_IDEMPOTENCY_TTL = 300  # 5 minutes - ignore duplicate calls within this window


def _check_idempotency(phone: str, call_sid: str = '') -> bool:
    """
    Check if this SOS trigger is a duplicate.
    Returns True if this is a DUPLICATE (should be skipped).
    Uses Redis if available, falls back to DB check.
    """
    # Build idempotency key from phone + call_sid + 5-minute window
    window = str(int(time.time()) // _IDEMPOTENCY_TTL)
    key_data = f"{phone}:{call_sid}:{window}"
    idem_key = f"{_IDEMPOTENCY_PREFIX}{hashlib.sha256(key_data.encode()).hexdigest()[:16]}"

    try:
        import redis
        redis_url = current_app.config.get('REDIS_URL', '')
        if redis_url:
            r = redis.from_url(redis_url, decode_responses=True)
            if r.get(idem_key):
                logger.warning(f"Duplicate SOS detected for phone {phone[-4:].rjust(len(phone), '*')}")
                return True
            r.setex(idem_key, _IDEMPOTENCY_TTL, '1')
            return False
    except Exception as e:
        logger.debug(f"Redis idempotency check unavailable: {e}")

    # Fallback: check DB for recent incident from same phone
    from datetime import datetime, timezone, timedelta
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=60)
    recent = Incident.query.filter(
        Incident.source_phone == phone,
        Incident.created_at >= cutoff,
    ).first()
    if recent:
        logger.warning(f"Duplicate SOS detected (DB check) for {phone[-4:].rjust(len(phone), '*')}")
        return True
    return False


def _process_sos_async(app, incident_id, phone):
    """Process SOS in background thread to meet <1s response requirement."""
    with app.app_context():
        try:
            dispatch_alerts(incident_id)
            check_velocity(phone)
            check_daily_volume(phone)
        except Exception as e:
            logger.error(f"Background SOS processing error for incident {incident_id}: {e}")


def _dispatch_sos(phone, cell_tower_id, call_sid, trigger_type):
    """Shared SOS creation logic for Exotel and KooKoo webhooks."""
    if not validate_phone(phone):
        logger.warning(f"Invalid phone number in SOS: {phone[-4:].rjust(len(phone), '*')}")
        return jsonify({'status': 'error', 'message': 'Invalid phone number'}), 400

    # Idempotency check
    if _check_idempotency(phone, call_sid):
        # Return 200 OK (not an error - just already processed)
        recent = Incident.query.filter_by(source_phone=phone).order_by(
            Incident.created_at.desc()
        ).first()
        return jsonify({
            'status': 'duplicate',
            'message': 'SOS already being processed',
            'incident_id': recent.id if recent else None,
        }), 200

    location_info = get_location_from_tower(cell_tower_id)
    user = User.query.filter_by(phone=phone, is_active=True).first()

    incident = Incident(
        user_id=user.id if user else None,
        source_phone=phone,
        trigger_type=trigger_type,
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

    # Try Celery first, fall back to thread
    try:
        from ..services.celery_tasks import dispatch_alerts_async
        dispatch_alerts_async.delay(incident_id, phone)
        logger.info(f"SOS dispatch queued via Celery for incident {incident_id}")
    except Exception:
        # Celery not available - use background thread
        app = current_app._get_current_object()
        thread = threading.Thread(target=_process_sos_async, args=(app, incident_id, phone), daemon=True)
        thread.start()

    return jsonify({'status': 'ok', 'incident_id': incident_id}), 200


@sos_bp.route('', methods=['POST'])
@limiter.limit("100/minute")
@validate_exotel_signature
def receive_sos():
    """Receive Exotel missed call webhook. Must respond within 1 second."""
    try:
        data = request.form.to_dict() if request.form else request.get_json(silent=True) or {}

        # ── Demo-friendly logging so the flow is visible in terminal ──
        is_sim = request.headers.get('X-Exotel-Sim') == 'true'
        tag = '[EXOTEL-SIM]' if is_sim else '[EXOTEL]'
        raw_phone = data.get('CallFrom') or data.get('From', 'unknown')
        call_sid = data.get('CallSid', 'N/A')
        status = data.get('Status') or data.get('CallStatus', 'N/A')
        logger.info(f"{tag} ━━ Webhook received ━━━━━━━━━━━━━━━━━━━━━")
        logger.info(f"{tag} 📞 Incoming call from   : {raw_phone}")
        logger.info(f"{tag}    CallSid              : {call_sid}")
        logger.info(f"{tag}    Status               : {status}")
        logger.info(f"{tag}    Direction            : {data.get('Direction', 'inbound')}")
        logger.info(f"{tag} 📵 Call dropped → triggering SOS")
        logger.info(f"{tag} 🚨 Dispatching alerts ...")

        caller_info = parse_exotel(data)

        if not caller_info or not caller_info.get('phone'):
            logger.warning(f"{tag} ❌ No caller number in payload — aborting")
            return jsonify({'status': 'error', 'message': 'Missing caller number'}), 400

        return _dispatch_sos(
            phone=caller_info['phone'],
            cell_tower_id=caller_info.get('cell_tower_id', ''),
            call_sid=caller_info.get('call_sid', ''),
            trigger_type=TriggerType.MISSED_CALL,
        )

    except Exception as e:
        logger.error(f"SOS endpoint error: {e}")
        return jsonify({'status': 'error', 'message': 'Internal error'}), 500


@sos_bp.route('/kookoo', methods=['POST'])
@limiter.limit("100/minute")
def receive_sos_kookoo():
    """KooKoo fallback webhook with API key validation."""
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

        return _dispatch_sos(
            phone=caller_info['phone'],
            cell_tower_id=caller_info.get('cell_tower_id', ''),
            call_sid=caller_info.get('session_id', ''),
            trigger_type=TriggerType.MISSED_CALL,
        )

    except Exception as e:
        logger.error(f"KooKoo SOS endpoint error: {e}")
        return jsonify({'status': 'error', 'message': 'Internal error'}), 500


@sos_bp.route('/trigger', methods=['POST'])
@jwt_required()
@permission_required('sos_trigger')
@limiter.limit("10/minute")
def trigger_sos_app():
    """
    App-based SOS trigger (smartphone users).
    POST /api/sos/trigger
    Body: { "latitude": float, "longitude": float }
    """
    user_id = get_jwt_identity()
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404

    data = request.get_json(silent=True) or {}
    latitude = data.get('latitude')
    longitude = data.get('longitude')

    if _check_idempotency(user.phone, f'app-{user_id}'):
        recent = Incident.query.filter_by(user_id=user_id).order_by(
            Incident.created_at.desc()
        ).first()
        return jsonify({
            'status': 'duplicate',
            'message': 'SOS already being processed',
            'incident_id': recent.id if recent else None,
        }), 200

    location_zone = 'App-triggered'
    if latitude and longitude:
        try:
            from ..services.location_service import reverse_geocode
            location_zone = reverse_geocode(latitude, longitude)
        except Exception:
            location_zone = f'{latitude:.4f}, {longitude:.4f}'

    incident = Incident(
        user_id=user.id,
        source_phone=user.phone,
        trigger_type=TriggerType.APP,
        status=IncidentStatus.ACTIVE,
        location_zone=location_zone,
        latitude=latitude,
        longitude=longitude,
    )
    db.session.add(incident)
    db.session.commit()

    incident_id = incident.id
    logger.info(f"App SOS triggered by user {user_id}: incident {incident_id}")

    try:
        from ..services.celery_tasks import dispatch_alerts_async
        dispatch_alerts_async.delay(incident_id, user.phone)
    except Exception:
        app = current_app._get_current_object()
        thread = threading.Thread(
            target=_process_sos_async, args=(app, incident_id, user.phone), daemon=True
        )
        thread.start()

    return jsonify({'status': 'ok', 'incident_id': incident_id}), 200


@sos_bp.route('/cancel/<incident_id>', methods=['POST'])
@jwt_required()
@permission_required('sos_trigger')
@limiter.limit("10/minute")
def cancel_sos(incident_id):
    """
    Cancel an active SOS (user-initiated false alarm).
    Notifies emergency contacts that the situation is resolved.
    """
    from ..utils.validators import validate_uuid
    from ..services.notification_service import send_sos_alert_to_contacts

    if not validate_uuid(incident_id):
        return jsonify({'error': 'Invalid incident ID'}), 400

    user_id = get_jwt_identity()
    incident = db.session.get(Incident, incident_id)

    if not incident:
        return jsonify({'error': 'Incident not found'}), 404

    if incident.user_id != str(user_id):
        return jsonify({'error': 'Access denied'}), 403

    if incident.status != IncidentStatus.ACTIVE:
        return jsonify({'error': 'Incident is not active', 'status': incident.status.value}), 400

    incident.status = IncidentStatus.CANCELLED
    incident.resolution_notes = 'Cancelled by user (false alarm)'
    db.session.commit()

    # Clear Redis idempotency key so user can trigger a new SOS
    try:
        from ..extensions import redis_client
        if redis_client:
            idem_key = f"sos:app:{user_id}"
            redis_client.delete(idem_key)
    except Exception:
        pass

    # Best-effort: notify contacts of cancellation
    try:
        from ..models import EmergencyContact
        contacts = EmergencyContact.query.filter_by(user_id=user_id).all()
        if contacts:
            cancel_incident = {
                'id': incident.id,
                'source_phone': incident.source_phone,
                'location_zone': incident.location_zone,
                'latitude': incident.latitude,
                'longitude': incident.longitude,
                'timestamp': incident.timestamp.isoformat() if incident.timestamp else None,
            }
            send_sos_alert_to_contacts(cancel_incident, contacts)
    except Exception as e:
        logger.error(f"Failed to send cancellation notification for {incident_id}: {e}")

    logger.info(f"SOS cancelled: {incident_id} by user {user_id}")
    return jsonify({
        'incident_id': incident_id,
        'status': 'cancelled',
        'message': 'SOS cancelled. Contacts have been notified.',
    }), 200


@sos_bp.route('/status/<incident_id>', methods=['GET'])
@jwt_required()
@permission_required(['sos_view_own', 'sos_view_all'])
@limiter.limit("60/minute")
def get_incident_status(incident_id):
    """Get incident status (owner or user with sos_view_all permission)."""
    from ..utils.validators import validate_uuid
    if not validate_uuid(incident_id):
        return jsonify({'error': 'Invalid incident ID'}), 400
    incident = db.session.get(Incident, incident_id)
    if not incident:
        return jsonify({'error': 'Incident not found'}), 404

    user_id = get_jwt_identity()
    is_owner = incident.user_id and incident.user_id == str(user_id)
    has_view_all = PermissionsService.check_permission(user_id, __import__(
        '..models.permissions', fromlist=['Permission']
    ).Permission.SOS_VIEW_ALL)

    if not is_owner and not has_view_all:
        return jsonify({'error': 'Access denied'}), 403
    return jsonify(incident.to_dict()), 200
