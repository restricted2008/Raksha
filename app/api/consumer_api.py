"""
RAKSHA Consumer API.
Dedicated API for consumer/end-user access to SOS and evidence features.

SOS Trigger Rules:
- Missed call trigger: Automatic via voice webhook
- Code trigger: ONLY "000" is valid (any other code = invalid)
- All other methods = invalid SOS trigger

Evidence Chain for Consumers:
- Only shows timestamps and location coordinates
- Full evidence details restricted to government portal
"""
import logging
from datetime import datetime, timezone
from functools import wraps
from flask import Blueprint, request, jsonify, g
from flask_jwt_extended import (
    jwt_required, get_jwt_identity, create_access_token,
    verify_jwt_in_request, get_jwt
)
from ..extensions import db, limiter
from ..models import User, Incident, TriggerType, IncidentStatus
from ..models.evidence import Evidence
from ..models.contact import EmergencyContact
from ..services.location_service import get_location_from_tower
from ..services.alert_service import dispatch_alerts
from ..utils.validators import validate_phone, validate_uuid

logger = logging.getLogger(__name__)

consumer_api_bp = Blueprint('consumer_api', __name__)

# Valid SOS trigger code - ONLY "000" is accepted
VALID_SOS_CODE = '000'


# ═══════════════════════════════════════════════════════════════════════════
# DECORATORS
# ═══════════════════════════════════════════════════════════════════════════

def consumer_auth_required(fn):
    """
    Decorator requiring consumer (regular user) authentication.
    Rejects government portal users - they should use their own portal.
    """
    @wraps(fn)
    def wrapper(*args, **kwargs):
        verify_jwt_in_request()
        claims = get_jwt()
        
        # Reject government users - they have their own portal
        if claims.get('user_type') == 'gov':
            return jsonify({
                'success': False,
                'error': 'Use government portal for official access'
            }), 403
        
        user_id = get_jwt_identity()
        user = db.session.get(User, user_id)
        
        if not user:
            return jsonify({'success': False, 'error': 'User not found'}), 404
        
        if not user.is_active:
            return jsonify({'success': False, 'error': 'Account is deactivated'}), 403
        
        g.consumer_user = user
        return fn(*args, **kwargs)
    return wrapper


def _mask_phone(phone: str) -> str:
    """Mask phone number for privacy in logs."""
    return phone[-4:].rjust(len(phone), '*') if phone else 'unknown'


# ═══════════════════════════════════════════════════════════════════════════
# SOS TRIGGER ENDPOINTS
# ═══════════════════════════════════════════════════════════════════════════

@consumer_api_bp.route('/sos/trigger', methods=['POST'])
@consumer_auth_required
@limiter.limit("10/minute")
def trigger_sos():
    """
    Consumer SOS trigger endpoint.
    
    VALID TRIGGERS:
    - code: "000" (ONLY this code is accepted)
    - type: "missed_call" (from voice webhook)
    
    Request: {
        "code": "000",           # Required - must be exactly "000"
        "latitude": 19.0760,     # Optional
        "longitude": 72.8777,    # Optional
        "cell_tower_id": "..."   # Optional
    }
    
    Response: {
        "success": true,
        "incident_id": "...",
        "message": "SOS triggered successfully",
        "location": {...}
    }
    """
    user = g.consumer_user
    data = request.get_json(silent=True) or {}
    
    code = str(data.get('code', '')).strip()
    
    # === CRITICAL: Validate SOS code ===
    if code != VALID_SOS_CODE:
        logger.warning(
            f"Invalid SOS code attempt: user={user.id} code={code} "
            f"phone={_mask_phone(user.phone)}"
        )
        return jsonify({
            'success': False,
            'error': 'Invalid SOS code',
            'message': 'Enter 000 to trigger emergency SOS'
        }), 400
    
    # Get location data
    latitude = data.get('latitude')
    longitude = data.get('longitude')
    cell_tower_id = data.get('cell_tower_id')
    
    # Try to resolve location from cell tower if coordinates not provided
    location_info = {}
    if cell_tower_id:
        location_info = get_location_from_tower(cell_tower_id)
        if not latitude:
            latitude = location_info.get('latitude')
        if not longitude:
            longitude = location_info.get('longitude')
    
    # Create incident
    incident = Incident(
        user_id=user.id,
        source_phone=user.phone,
        trigger_type=TriggerType.APP,
        status=IncidentStatus.ACTIVE,
        cell_tower_id=cell_tower_id,
        location_zone=location_info.get('zone', 'Unknown Area'),
        latitude=latitude,
        longitude=longitude,
        extra_data={
            'trigger_method': 'consumer_code',
            'code_used': '000',  # Don't log actual code for security
            'app_version': data.get('app_version'),
        },
    )
    db.session.add(incident)
    db.session.commit()
    
    incident_id = incident.id
    logger.info(f"Consumer SOS triggered: incident={incident_id} user={user.id}")
    
    # Dispatch alerts asynchronously
    try:
        from ..services.celery_tasks import dispatch_alerts_async
        dispatch_alerts_async.delay(incident_id, user.phone)
    except Exception:
        # Celery not available - use thread
        import threading
        from flask import current_app
        app = current_app._get_current_object()
        
        def _dispatch(app, incident_id, phone):
            with app.app_context():
                dispatch_alerts(incident_id)
        
        thread = threading.Thread(
            target=_dispatch,
            args=(app, incident_id, user.phone),
            daemon=True
        )
        thread.start()
    
    return jsonify({
        'success': True,
        'incident_id': incident_id,
        'message': 'SOS triggered successfully. Help is on the way.',
        'location': {
            'latitude': latitude,
            'longitude': longitude,
            'zone': location_info.get('zone', 'Unknown Area'),
        },
        'status': 'ACTIVE',
        'timestamp': incident.created_at.isoformat(),
    }), 201


@consumer_api_bp.route('/sos/missed-call', methods=['POST'])
@limiter.limit("100/minute")
def missed_call_trigger():
    """
    Missed call SOS trigger (from voice webhook).
    This is the automatic trigger when user makes a missed call.
    
    Request: {
        "phone": "+919876543210",
        "cell_tower_id": "404-10-1234-56789",
        "call_sid": "..."
    }
    """
    data = request.get_json(silent=True) or {}
    
    phone = data.get('phone', data.get('From', ''))
    if not phone or not validate_phone(phone):
        return jsonify({
            'success': False,
            'error': 'Valid phone number required'
        }), 400
    
    cell_tower_id = data.get('cell_tower_id', '')
    call_sid = data.get('call_sid', data.get('CallSid', ''))
    
    # Get location from cell tower
    location_info = get_location_from_tower(cell_tower_id)
    
    # Find or identify user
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
        extra_data={
            'trigger_method': 'missed_call',
            'call_sid': call_sid,
        },
    )
    db.session.add(incident)
    db.session.commit()
    
    incident_id = incident.id
    logger.info(f"Missed call SOS: incident={incident_id} phone={_mask_phone(phone)}")
    
    # Dispatch alerts
    try:
        from ..services.celery_tasks import dispatch_alerts_async
        dispatch_alerts_async.delay(incident_id, phone)
    except Exception:
        import threading
        from flask import current_app
        app = current_app._get_current_object()
        
        def _dispatch(app, incident_id, phone):
            with app.app_context():
                dispatch_alerts(incident_id)
        
        thread = threading.Thread(
            target=_dispatch,
            args=(app, incident_id, phone),
            daemon=True
        )
        thread.start()
    
    return jsonify({
        'success': True,
        'status': 'ok',
        'incident_id': incident_id,
    }), 200


@consumer_api_bp.route('/sos/cancel/<incident_id>', methods=['POST'])
@consumer_auth_required
@limiter.limit("10/minute")
def cancel_sos(incident_id):
    """
    Cancel an active SOS (user-initiated).
    Only the user who triggered it can cancel.
    """
    if not validate_uuid(incident_id):
        return jsonify({'success': False, 'error': 'Invalid incident ID'}), 400
    
    user = g.consumer_user
    incident = db.session.get(Incident, incident_id)
    
    if not incident:
        return jsonify({'success': False, 'error': 'Incident not found'}), 404
    
    # Only owner can cancel
    if incident.user_id != user.id:
        return jsonify({'success': False, 'error': 'Access denied'}), 403
    
    if incident.status != IncidentStatus.ACTIVE:
        return jsonify({
            'success': False,
            'error': f'Cannot cancel - incident is {incident.status.value}'
        }), 400
    
    incident.status = IncidentStatus.CANCELLED
    incident.resolved_at = datetime.now(timezone.utc)
    incident.resolution_notes = 'Cancelled by user'
    db.session.commit()
    
    logger.info(f"SOS cancelled by user: incident={incident_id} user={user.id}")
    
    return jsonify({
        'success': True,
        'message': 'SOS cancelled successfully',
        'incident_id': incident_id,
        'status': 'CANCELLED',
    }), 200


# ═══════════════════════════════════════════════════════════════════════════
# INCIDENT STATUS & TRACKING
# ═══════════════════════════════════════════════════════════════════════════

@consumer_api_bp.route('/incidents', methods=['GET'])
@consumer_auth_required
def list_my_incidents():
    """
    List all incidents for the current consumer.
    Returns basic info without sensitive evidence details.
    """
    user = g.consumer_user
    
    page = request.args.get('page', 1, type=int)
    per_page = min(request.args.get('per_page', 20, type=int), 50)
    
    query = Incident.query.filter_by(user_id=user.id).order_by(
        Incident.created_at.desc()
    )
    
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    
    incidents = []
    for inc in pagination.items:
        incidents.append({
            'id': inc.id,
            'status': inc.status.value,
            'trigger_type': inc.trigger_type.value if inc.trigger_type else 'unknown',
            'location_zone': inc.location_zone,
            'created_at': inc.created_at.isoformat() if inc.created_at else None,
            'resolved_at': inc.resolved_at.isoformat() if inc.resolved_at else None,
        })
    
    return jsonify({
        'success': True,
        'incidents': incidents,
        'total': pagination.total,
        'page': page,
        'pages': pagination.pages,
    }), 200


@consumer_api_bp.route('/incidents/<incident_id>', methods=['GET'])
@consumer_auth_required
def get_incident_status(incident_id):
    """
    Get status of a specific incident.
    Only shows consumer-safe information.
    """
    if not validate_uuid(incident_id):
        return jsonify({'success': False, 'error': 'Invalid incident ID'}), 400
    
    user = g.consumer_user
    incident = db.session.get(Incident, incident_id)
    
    if not incident:
        return jsonify({'success': False, 'error': 'Incident not found'}), 404
    
    # Only owner can view
    if incident.user_id != user.id:
        return jsonify({'success': False, 'error': 'Access denied'}), 403
    
    # Count alerts sent
    from ..models.alert_log import AlertLog, AlertStatus
    alerts_sent = AlertLog.query.filter_by(
        incident_id=incident_id,
        status=AlertStatus.SENT
    ).count()
    
    return jsonify({
        'success': True,
        'incident': {
            'id': incident.id,
            'status': incident.status.value,
            'trigger_type': incident.trigger_type.value if incident.trigger_type else 'unknown',
            'location_zone': incident.location_zone,
            'latitude': incident.latitude,
            'longitude': incident.longitude,
            'created_at': incident.created_at.isoformat() if incident.created_at else None,
            'resolved_at': incident.resolved_at.isoformat() if incident.resolved_at else None,
            'alerts_sent': alerts_sent,
        }
    }), 200


# ═══════════════════════════════════════════════════════════════════════════
# CONSUMER EVIDENCE CHAIN (Timestamps + Coordinates Only)
# ═══════════════════════════════════════════════════════════════════════════

@consumer_api_bp.route('/incidents/<incident_id>/evidence-chain', methods=['GET'])
@consumer_auth_required
def get_evidence_chain(incident_id):
    """
    Get evidence chain for consumer - ONLY timestamps and coordinates.
    
    Consumer view is restricted to:
    - Evidence timestamps
    - Location coordinates at each point
    - Blockchain verification status
    
    Full evidence details (files, hashes, etc.) are ONLY available
    to government portal users.
    """
    if not validate_uuid(incident_id):
        return jsonify({'success': False, 'error': 'Invalid incident ID'}), 400
    
    user = g.consumer_user
    incident = db.session.get(Incident, incident_id)
    
    if not incident:
        return jsonify({'success': False, 'error': 'Incident not found'}), 404
    
    # Only owner can view their evidence chain
    if incident.user_id != user.id:
        return jsonify({'success': False, 'error': 'Access denied'}), 403
    
    # Get evidence records
    evidence_list = Evidence.query.filter_by(incident_id=incident_id).order_by(
        Evidence.timestamp.asc()
    ).all()
    
    # Build consumer-safe evidence chain (timestamps + coordinates only)
    chain = []
    for ev in evidence_list:
        entry = {
            'sequence': len(chain) + 1,
            'timestamp': ev.timestamp.isoformat() if ev.timestamp else None,
            'type': ev.type.value if ev.type else 'unknown',
            'recorded_at': ev.created_at.isoformat() if ev.created_at else None,
        }
        
        # Add location if it's location-type evidence
        if ev.type and ev.type.value == 'location':
            # Location coordinates would be in extra_data or parsed from file
            entry['has_coordinates'] = True
        
        chain.append(entry)
    
    # Add incident location as first point if exists
    incident_location = None
    if incident.latitude and incident.longitude:
        incident_location = {
            'latitude': incident.latitude,
            'longitude': incident.longitude,
            'timestamp': incident.created_at.isoformat() if incident.created_at else None,
            'source': 'sos_trigger',
        }
    
    # Check blockchain verification
    blockchain_verified = False
    try:
        from ..services.blockchain_service import BlockchainService
        chain_result = BlockchainService.verify_chain()
        blockchain_verified = chain_result.get('valid', False)
    except Exception:
        pass
    
    return jsonify({
        'success': True,
        'incident_id': incident_id,
        'evidence_chain': {
            'incident_location': incident_location,
            'timeline': chain,
            'total_entries': len(chain),
            'blockchain_verified': blockchain_verified,
            'first_recorded': chain[0]['timestamp'] if chain else None,
            'last_recorded': chain[-1]['timestamp'] if chain else None,
        },
        'note': 'Full evidence details available to authorized officials only',
    }), 200


@consumer_api_bp.route('/incidents/<incident_id>/location-timeline', methods=['GET'])
@consumer_auth_required
def get_location_timeline(incident_id):
    """
    Get location timeline for an incident.
    Shows coordinates and timestamps only - no sensitive evidence data.
    """
    if not validate_uuid(incident_id):
        return jsonify({'success': False, 'error': 'Invalid incident ID'}), 400
    
    user = g.consumer_user
    incident = db.session.get(Incident, incident_id)
    
    if not incident:
        return jsonify({'success': False, 'error': 'Incident not found'}), 404
    
    if incident.user_id != user.id:
        return jsonify({'success': False, 'error': 'Access denied'}), 403
    
    timeline = []
    
    # Add SOS trigger location
    if incident.latitude and incident.longitude:
        timeline.append({
            'event': 'SOS Triggered',
            'latitude': incident.latitude,
            'longitude': incident.longitude,
            'timestamp': incident.created_at.isoformat() if incident.created_at else None,
            'accuracy': 'cell_tower' if incident.cell_tower_id else 'gps',
        })
    
    # Add any location updates from extra_data
    extra = incident.extra_data or {}
    if 'location_updates' in extra:
        for update in extra['location_updates']:
            timeline.append({
                'event': 'Location Update',
                'latitude': update.get('latitude'),
                'longitude': update.get('longitude'),
                'timestamp': update.get('timestamp'),
                'accuracy': update.get('accuracy', 'unknown'),
            })
    
    # Add assigned police station if exists
    if 'assigned_police_station' in extra:
        station = extra['assigned_police_station']
        timeline.append({
            'event': 'Police Station Assigned',
            'station_name': station.get('name'),
            'station_distance_km': station.get('distance_km'),
            'timestamp': station.get('assigned_at'),
        })
    
    # Add resolution if resolved
    if incident.resolved_at:
        timeline.append({
            'event': 'Incident Resolved',
            'timestamp': incident.resolved_at.isoformat(),
            'status': incident.status.value,
        })
    
    return jsonify({
        'success': True,
        'incident_id': incident_id,
        'location_timeline': timeline,
        'current_status': incident.status.value,
    }), 200


# ═══════════════════════════════════════════════════════════════════════════
# EMERGENCY CONTACTS
# ═══════════════════════════════════════════════════════════════════════════

@consumer_api_bp.route('/contacts', methods=['GET'])
@consumer_auth_required
def list_contacts():
    """List consumer's emergency contacts."""
    user = g.consumer_user
    contacts = EmergencyContact.query.filter_by(user_id=user.id).all()
    
    return jsonify({
        'success': True,
        'contacts': [c.to_dict() for c in contacts],
        'count': len(contacts),
    }), 200


@consumer_api_bp.route('/contacts', methods=['POST'])
@consumer_auth_required
@limiter.limit("20/minute")
def add_contact():
    """Add a new emergency contact."""
    user = g.consumer_user
    data = request.get_json(silent=True) or {}
    
    name = data.get('name', '').strip()
    phone = data.get('phone', '').strip()
    relationship = data.get('relationship', '').strip()
    
    if not name or not phone:
        return jsonify({
            'success': False,
            'error': 'Name and phone are required'
        }), 400
    
    if not validate_phone(phone):
        return jsonify({
            'success': False,
            'error': 'Invalid phone number format'
        }), 400
    
    # Check for duplicate
    existing = EmergencyContact.query.filter_by(
        user_id=user.id,
        phone=phone
    ).first()
    
    if existing:
        return jsonify({
            'success': False,
            'error': 'Contact with this phone already exists'
        }), 409
    
    contact = EmergencyContact(
        user_id=user.id,
        name=name,
        phone=phone,
        relationship=relationship or None,
    )
    db.session.add(contact)
    db.session.commit()
    
    return jsonify({
        'success': True,
        'contact': contact.to_dict(),
    }), 201


@consumer_api_bp.route('/contacts/<contact_id>', methods=['DELETE'])
@consumer_auth_required
def delete_contact(contact_id):
    """Delete an emergency contact."""
    user = g.consumer_user
    
    contact = db.session.get(EmergencyContact, contact_id)
    if not contact:
        return jsonify({'success': False, 'error': 'Contact not found'}), 404
    
    if contact.user_id != user.id:
        return jsonify({'success': False, 'error': 'Access denied'}), 403
    
    db.session.delete(contact)
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': 'Contact deleted',
    }), 200


# ═══════════════════════════════════════════════════════════════════════════
# PROFILE & SETTINGS
# ═══════════════════════════════════════════════════════════════════════════

@consumer_api_bp.route('/profile', methods=['GET'])
@consumer_auth_required
def get_profile():
    """Get consumer profile."""
    user = g.consumer_user
    
    # Count incidents
    incident_count = Incident.query.filter_by(user_id=user.id).count()
    contact_count = EmergencyContact.query.filter_by(user_id=user.id).count()
    
    return jsonify({
        'success': True,
        'profile': {
            'id': user.id,
            'name': user.name,
            'phone': user.phone,
            'email': user.email,
            'is_verified': user.is_verified,
            'created_at': user.created_at.isoformat() if user.created_at else None,
        },
        'stats': {
            'total_incidents': incident_count,
            'emergency_contacts': contact_count,
        }
    }), 200


@consumer_api_bp.route('/profile', methods=['PATCH'])
@consumer_auth_required
@limiter.limit("10/minute")
def update_profile():
    """Update consumer profile."""
    user = g.consumer_user
    data = request.get_json(silent=True) or {}
    
    if 'name' in data:
        user.name = data['name'].strip()
    
    if 'email' in data:
        user.email = data['email'].strip().lower() or None
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': 'Profile updated',
    }), 200


# ═══════════════════════════════════════════════════════════════════════════
# BLOCKCHAIN VERIFICATION (Consumer View)
# ═══════════════════════════════════════════════════════════════════════════

@consumer_api_bp.route('/incidents/<incident_id>/verify', methods=['GET'])
@consumer_auth_required
def verify_incident_blockchain(incident_id):
    """
    Verify incident evidence is on blockchain.
    Consumer can verify their evidence hasn't been tampered with.
    Shows verification status only - not actual evidence content.
    """
    if not validate_uuid(incident_id):
        return jsonify({'success': False, 'error': 'Invalid incident ID'}), 400
    
    user = g.consumer_user
    incident = db.session.get(Incident, incident_id)
    
    if not incident:
        return jsonify({'success': False, 'error': 'Incident not found'}), 404
    
    if incident.user_id != user.id:
        return jsonify({'success': False, 'error': 'Access denied'}), 403
    
    from ..services.blockchain_service import BlockchainService
    
    evidence_list = Evidence.query.filter_by(incident_id=incident_id).all()
    
    verification_results = []
    for ev in evidence_list:
        result = BlockchainService.verify_evidence(ev.id, ev.sha256_hash)
        verification_results.append({
            'evidence_type': ev.type.value if ev.type else 'unknown',
            'timestamp': ev.timestamp.isoformat() if ev.timestamp else None,
            'verified': result.get('verified', False),
            'on_blockchain': result.get('on_chain', False),
        })
    
    all_verified = all(r['verified'] for r in verification_results) if verification_results else False
    
    return jsonify({
        'success': True,
        'incident_id': incident_id,
        'verification': {
            'total_evidence': len(verification_results),
            'all_verified': all_verified,
            'tamper_proof': all_verified,
            'results': verification_results,
        },
        'message': 'Your evidence is securely stored and verified' if all_verified else 'Verification in progress',
    }), 200
