import logging
import threading
import hashlib
import time
import base64
from urllib.parse import urlparse, urlunparse
from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from ..extensions import db, limiter, redis_client
from ..models import Incident, User, TriggerType, IncidentStatus
from ..models.permissions import Permission
from ..services.exotel_service import parse_webhook as parse_exotel
from ..services.twilio_service import parse_webhook as parse_twilio
from ..services.kookoo_service import parse_webhook as parse_kookoo
from ..services.location_service import get_location_from_tower
from ..services.alert_service import dispatch_alerts
from ..services.abuse_detection_service import check_velocity, check_daily_volume
from ..services.permissions_service import PermissionsService
from ..utils.validators import validate_phone
from ..utils.decorators import (
    validate_twilio_signature,
    permission_required,
)
from ..utils.runtime import is_live_mode
import hmac as hmac_mod

logger = logging.getLogger(__name__)

sos_bp = Blueprint('sos', __name__)

# ── Idempotency: prevent duplicate SOS from the same call ──
_IDEMPOTENCY_PREFIX = 'raksha:sos:idem:'


def _mask_phone(phone: str) -> str:
    return phone[-4:].rjust(len(phone), '*') if phone else 'unknown'


def _app_idempotency_ttl() -> int:
    return int(current_app.config.get('APP_SOS_IDEMPOTENCY_TTL_SECONDS', 300))


def _webhook_idempotency_ttl() -> int:
    return int(current_app.config.get('WEBHOOK_SOS_IDEMPOTENCY_TTL_SECONDS', 86400))


def _build_idempotency_key(phone: str, event_id: str = '', scope: str = 'generic') -> str:
    """
    Build a deterministic idempotency key.
    Stable external event IDs (CallSid/session id) do not rotate by time window.
    """
    if event_id:
        digest_input = f"{scope}:{event_id}"
    else:
        window = str(int(time.time()) // _app_idempotency_ttl())
        digest_input = f"{scope}:{phone}:{window}"
    digest = hashlib.sha256(digest_input.encode()).hexdigest()[:32]
    return f"{_IDEMPOTENCY_PREFIX}{scope}:{digest}"


def _get_idempotency_redis():
    """Use the shared Redis client when available, otherwise create a short-lived client."""
    if redis_client is not None:
        return redis_client

    try:
        import redis
        redis_url = current_app.config.get('REDIS_URL', '')
        if redis_url:
            return redis.from_url(redis_url, decode_responses=True)
    except Exception as exc:
        logger.debug(f"Redis idempotency client unavailable: {exc}")
    return None


def _check_idempotency(
    phone: str,
    event_id: str = '',
    scope: str = 'generic',
    ttl_seconds: int | None = None,
) -> bool:
    """
    Check if this SOS trigger is a duplicate.
    Returns True if this is a DUPLICATE (should be skipped).
    Uses Redis if available, falls back to DB check.
    """
    ttl_seconds = ttl_seconds or _app_idempotency_ttl()
    idem_key = _build_idempotency_key(phone, event_id=event_id, scope=scope)

    try:
        r = _get_idempotency_redis()
        if r is not None:
            reserved = r.set(idem_key, '1', ex=ttl_seconds, nx=True)
            if reserved:
                return False
            logger.warning(f"Duplicate SOS detected for phone {_mask_phone(phone)}")
            return True
    except Exception as e:
        logger.debug(f"Redis idempotency check unavailable: {e}")

    # Fallback: check DB for recent incident from same phone / event id
    from datetime import datetime, timezone, timedelta
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=min(ttl_seconds, 3600))
    recent_incidents = Incident.query.filter(
        Incident.source_phone == phone,
        Incident.created_at >= cutoff,
    ).order_by(Incident.created_at.desc()).all()

    if event_id:
        for incident in recent_incidents:
            extra = incident.extra_data or {}
            if extra.get('provider_event_id') == event_id:
                logger.warning(f"Duplicate SOS detected (DB event check) for {_mask_phone(phone)}")
                return True

    if not event_id and recent_incidents:
        logger.warning(f"Duplicate SOS detected (DB phone check) for {_mask_phone(phone)}")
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


def _dispatch_sos(phone, cell_tower_id, call_sid, trigger_type, source_meta=None):
    """Shared SOS creation logic for Exotel and KooKoo webhooks."""
    if not validate_phone(phone):
        logger.warning(f"Invalid phone number in SOS: {_mask_phone(phone)}")
        return jsonify({'status': 'error', 'message': 'Invalid phone number'}), 400

    # Idempotency check
    if _check_idempotency(
        phone,
        event_id=call_sid,
        scope='webhook',
        ttl_seconds=_webhook_idempotency_ttl(),
    ):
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
        extra_data=source_meta or None,
    )
    db.session.add(incident)
    db.session.commit()

    incident_id = incident.id
    logger.info(f"SOS incident created: {incident_id} from phone: {_mask_phone(phone)}")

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


_SUPPORTED_VOICE_PROVIDERS = ('twilio', 'kookoo', 'exotel')
_DEFAULT_VOICE_PROVIDER_ORDER = ('twilio', 'kookoo')


def _voice_provider_order() -> list[str]:
    raw = str(
        current_app.config.get(
            'SOS_VOICE_PROVIDER_ORDER',
            ','.join(_DEFAULT_VOICE_PROVIDER_ORDER),
        )
    ).strip()
    if not raw:
        return list(_DEFAULT_VOICE_PROVIDER_ORDER)
    order: list[str] = []
    seen: set[str] = set()
    for item in raw.split(','):
        normalized = item.strip().lower()
        if normalized in _SUPPORTED_VOICE_PROVIDERS and normalized not in seen:
            order.append(normalized)
            seen.add(normalized)
    if not order:
        return list(_DEFAULT_VOICE_PROVIDER_ORDER)
    return order


def _is_provider_candidate(provider: str, data: dict) -> bool:
    if provider == 'twilio':
        return bool(
            request.headers.get('X-Twilio-Signature')
            or ('From' in data and 'CallFrom' not in data)
            or 'Caller' in data
        )
    if provider == 'kookoo':
        return bool(
            {'caller', 'called', 'sid'} & set(data.keys())
            or request.args.get('api_key')
            or data.get('api_key')
        )
    if provider == 'exotel':
        return bool(
            request.headers.get('X-Exotel-Signature')
            or 'CallFrom' in data
            or 'CircleName' in data
            or 'AccountSid' in data
        )
    return False


def _validate_twilio_signature_for_request(data: dict) -> tuple[bool, tuple | None]:
    signature = request.headers.get('X-Twilio-Signature', '')
    token = current_app.config.get('TWILIO_AUTH_TOKEN', '')

    if not token:
        if is_live_mode():
            logger.error("CRITICAL: TWILIO_AUTH_TOKEN not configured in live mode - rejecting request")
            return False, (jsonify({'error': 'Webhook authentication not configured'}), 503)
        return True, None

    if not signature:
        return False, (jsonify({'error': 'Missing signature'}), 401)

    base_url = str(current_app.config.get('BASE_URL', '')).strip().rstrip('/')
    if base_url:
        parsed = urlparse(request.url)
        request_url = f"{base_url}{parsed.path}"
        if parsed.query:
            request_url = f"{request_url}?{parsed.query}"
    else:
        request_url = request.url

    params = request.form.to_dict(flat=True) if request.form else {}
    for k, v in data.items():
        if k not in params:
            params[k] = '' if v is None else str(v)

    payload = request_url + ''.join(f'{k}{params[k]}' for k in sorted(params))
    digest = hmac_mod.new(token.encode(), payload.encode(), hashlib.sha1).digest()
    expected_signature = base64.b64encode(digest).decode()

    if hmac_mod.compare_digest(signature, expected_signature):
        return True, None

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
    normalized_digest = hmac_mod.new(token.encode(), normalized_payload.encode(), hashlib.sha1).digest()
    normalized_signature = base64.b64encode(normalized_digest).decode()
    if hmac_mod.compare_digest(signature, normalized_signature):
        return True, None

    return False, (jsonify({'error': 'Invalid signature'}), 401)


def _validate_exotel_signature_for_request() -> tuple[bool, tuple | None]:
    signature = request.headers.get('X-Exotel-Signature', '')
    token = current_app.config.get('EXOTEL_TOKEN', '')

    if not token:
        if is_live_mode():
            logger.error("CRITICAL: EXOTEL_TOKEN not configured in live mode - rejecting request")
            return False, (jsonify({'error': 'Webhook authentication not configured'}), 503)
        return True, None

    if not signature:
        return False, (jsonify({'error': 'Missing signature'}), 401)

    body = request.get_data()
    expected = hmac_mod.new(token.encode(), body, hashlib.sha256).hexdigest()
    if not hmac_mod.compare_digest(signature, expected):
        return False, (jsonify({'error': 'Invalid signature'}), 401)
    return True, None


def _validate_kookoo_key_for_request() -> tuple[bool, tuple | None]:
    kookoo_key = current_app.config.get('KOOKOO_API_KEY', '')
    request_key = request.args.get('api_key', '') or request.form.get('api_key', '')

    if not kookoo_key:
        if is_live_mode():
            logger.error("CRITICAL: KOOKOO_API_KEY not configured in live mode - rejecting request")
            return False, (jsonify({'error': 'Webhook authentication not configured'}), 503)
        return True, None

    if not request_key:
        return False, (jsonify({'error': 'Unauthorized'}), 401)
    if not hmac_mod.compare_digest(kookoo_key, request_key):
        return False, (jsonify({'error': 'Unauthorized'}), 401)
    return True, None


def _parse_and_authenticate_voice_provider(data: dict) -> tuple[str | None, dict | None, tuple | None]:
    order = _voice_provider_order()
    providers = [p for p in order if _is_provider_candidate(p, data)]
    if not providers:
        providers = order

    parsers = {
        'twilio': parse_twilio,
        'kookoo': parse_kookoo,
        'exotel': parse_exotel,
    }
    validators = {
        'twilio': lambda: _validate_twilio_signature_for_request(data),
        'kookoo': _validate_kookoo_key_for_request,
        'exotel': _validate_exotel_signature_for_request,
    }
    auth_failures: list[tuple] = []

    for provider in providers:
        valid, error_response = validators[provider]()
        if not valid:
            auth_failures.append(error_response)
            continue

        caller_info = parsers[provider](data)
        if caller_info and caller_info.get('phone'):
            return provider, caller_info, None

    if auth_failures:
        return None, None, auth_failures[0]
    return None, None, (jsonify({'status': 'error', 'message': 'Missing caller number'}), 400)


@sos_bp.route('', methods=['POST'])
@limiter.limit("100/minute")
def receive_sos():
    """Primary voice webhook with provider order: Twilio -> KooKoo."""
    try:
        data = request.form.to_dict() if request.form else request.get_json(silent=True) or {}
        if not data:
            return jsonify({'status': 'error', 'message': 'Missing caller number'}), 400
        provider, caller_info, error_response = _parse_and_authenticate_voice_provider(data)
        if error_response is not None:
            return error_response

        tag = f"[{provider.upper()}]"
        raw_phone = caller_info.get('phone', 'unknown')
        call_sid = caller_info.get('call_sid') or caller_info.get('session_id') or 'N/A'
        status = caller_info.get('status', 'N/A')
        logger.info(f"{tag} Voice webhook accepted for phone {_mask_phone(raw_phone)} sid={call_sid} status={status}")

        return _dispatch_sos(
            phone=caller_info['phone'],
            cell_tower_id=caller_info.get('cell_tower_id', ''),
            call_sid=caller_info.get('call_sid') or caller_info.get('session_id', ''),
            trigger_type=TriggerType.MISSED_CALL,
            source_meta={
                'provider': provider,
                'provider_event_id': caller_info.get('call_sid') or caller_info.get('session_id', ''),
                'webhook_status': caller_info.get('status', ''),
            },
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
    if not kookoo_key and is_live_mode():
        logger.error("CRITICAL: KOOKOO_API_KEY not configured in live mode - rejecting request")
        return jsonify({'status': 'error', 'message': 'Webhook authentication not configured'}), 503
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
            source_meta={
                'provider': 'kookoo',
                'provider_event_id': caller_info.get('session_id', ''),
            },
        )

    except Exception as e:
        logger.error(f"KooKoo SOS endpoint error: {e}")
        return jsonify({'status': 'error', 'message': 'Internal error'}), 500


@sos_bp.route('/twilio', methods=['POST'])
@limiter.limit("100/minute")
@validate_twilio_signature
def receive_sos_twilio():
    """Receive Twilio voice webhook and trigger SOS."""
    try:
        data = request.form.to_dict() if request.form else request.get_json(silent=True) or {}
        caller_info = parse_twilio(data)

        if not caller_info or not caller_info.get('phone'):
            return jsonify({'status': 'error', 'message': 'Missing caller number'}), 400

        return _dispatch_sos(
            phone=caller_info['phone'],
            cell_tower_id=caller_info.get('cell_tower_id', ''),
            call_sid=caller_info.get('call_sid', ''),
            trigger_type=TriggerType.MISSED_CALL,
            source_meta={
                'provider': 'twilio',
                'provider_event_id': caller_info.get('call_sid', ''),
                'webhook_status': caller_info.get('status', ''),
            },
        )

    except Exception as e:
        logger.error(f"Twilio SOS endpoint error: {e}")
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

    app_event_id = f"app:{user_id}"
    if _check_idempotency(
        user.phone,
        event_id=app_event_id,
        scope='app',
        ttl_seconds=_app_idempotency_ttl(),
    ):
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
        extra_data={'provider': 'app', 'provider_event_id': app_event_id},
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
        r = _get_idempotency_redis()
        if r is not None:
            idem_key = _build_idempotency_key(
                incident.source_phone or '',
                event_id=f"app:{user_id}",
                scope='app',
            )
            r.delete(idem_key)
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
    has_view_all = PermissionsService.check_permission(user_id, Permission.SOS_VIEW_ALL)

    if not is_owner and not has_view_all:
        return jsonify({'error': 'Access denied'}), 403
    return jsonify(incident.to_dict()), 200
