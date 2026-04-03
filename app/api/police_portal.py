"""
RAKSHA Police Portal API.
Specialized portal for police department with location tracking,
nearest station assignment, and blockchain evidence access.
"""
import logging
from datetime import datetime, timezone
from functools import wraps
from flask import Blueprint, request, jsonify, g, render_template
from flask_jwt_extended import (
    create_access_token, jwt_required, get_jwt_identity,
    verify_jwt_in_request, get_jwt
)
from ..extensions import db, limiter
from ..models.gov_user import GovUser, GovDepartment, GovRank, GovCaseAssignment, GovActionLog
from ..models.incident import Incident, IncidentStatus
from ..models.evidence import Evidence
from ..services.police_station_service import (
    find_nearest_police_stations,
    assign_nearest_station_to_incident,
)
from ..services.fir_service import compile_fir_package
from ..utils.validators import validate_uuid

logger = logging.getLogger(__name__)

police_bp = Blueprint('police_portal', __name__)


# ═══════════════════════════════════════════════════════════════════════════
# DECORATORS
# ═══════════════════════════════════════════════════════════════════════════

def police_required(fn):
    """Decorator to require police department authentication."""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        verify_jwt_in_request()
        claims = get_jwt()
        
        if claims.get('user_type') != 'gov':
            return jsonify({'success': False, 'error': 'Government authentication required'}), 403
        
        user_id = get_jwt_identity()
        gov_user = db.session.get(GovUser, user_id)
        
        if not gov_user:
            return jsonify({'success': False, 'error': 'User not found'}), 404
        
        if not gov_user.is_active:
            return jsonify({'success': False, 'error': 'Account is deactivated'}), 403
        
        if not gov_user.is_verified:
            return jsonify({'success': False, 'error': 'Account pending verification'}), 403
        
        # Police department check
        if gov_user.department != GovDepartment.POLICE and not gov_user.is_admin:
            return jsonify({'success': False, 'error': 'Police department access required'}), 403
        
        g.police_user = gov_user
        return fn(*args, **kwargs)
    return wrapper


def log_police_action(action, resource_type=None, resource_id=None, details=None):
    """Log police portal action for audit trail."""
    try:
        log = GovActionLog(
            gov_user_id=g.police_user.id,
            action=f'police_{action}',
            resource_type=resource_type,
            resource_id=resource_id,
            details=details,
            ip_address=request.remote_addr,
            user_agent=request.user_agent.string[:500] if request.user_agent else None,
        )
        db.session.add(log)
        db.session.commit()
    except Exception as e:
        logger.error(f"Failed to log police action: {e}")


# ═══════════════════════════════════════════════════════════════════════════
# AUTHENTICATION (Uses Government Portal auth)
# ═══════════════════════════════════════════════════════════════════════════

@police_bp.route('/login', methods=['GET'])
def police_login_page():
    """Render police portal login page."""
    return render_template('police/login.html')


@police_bp.route('/dashboard', methods=['GET'])
def police_dashboard_page():
    """Render police portal dashboard page."""
    return render_template('police/dashboard.html')


@police_bp.route('/admin', methods=['GET'])
def police_admin_page():
    """Render police portal admin page for user verification."""
    return render_template('police/admin.html')


@police_bp.route('/auth/login', methods=['POST'])
@limiter.limit("10/minute")
def police_login():
    """
    Police officer login (requires police department).
    
    Request: { "email": "...", "password": "..." }
    Response: { "success": true, "token": "...", "user": {...} }
    """
    data = request.get_json(silent=True) or {}
    email = data.get('email', '').strip().lower()
    password = data.get('password', '')
    
    if not email or not password:
        return jsonify({'success': False, 'error': 'Email and password required'}), 400
    
    gov_user = GovUser.query.filter_by(email=email).first()
    
    if not gov_user or not gov_user.check_password(password):
        logger.warning(f"Failed police login attempt for: {email}")
        return jsonify({'success': False, 'error': 'Invalid credentials'}), 401
    
    if gov_user.department != GovDepartment.POLICE:
        return jsonify({'success': False, 'error': 'Police department credentials required'}), 403
    
    if not gov_user.is_active:
        return jsonify({'success': False, 'error': 'Account is deactivated'}), 403
    
    if not gov_user.is_verified:
        return jsonify({'success': False, 'error': 'Account pending verification'}), 403
    
    # Update login info
    gov_user.last_login = datetime.now(timezone.utc)
    gov_user.last_login_ip = request.remote_addr
    db.session.commit()
    
    # Create JWT with police-specific claims
    access_token = create_access_token(
        identity=str(gov_user.id),
        additional_claims={
            'user_type': 'gov',
            'department': 'police',
            'station': gov_user.station_name,
            'district': gov_user.district,
        }
    )
    
    logger.info(f"Police officer logged in: {gov_user.employee_id}")
    
    return jsonify({
        'success': True,
        'token': access_token,
        'user': gov_user.to_dict(),
    }), 200


@police_bp.route('/auth/me', methods=['GET'])
@police_required
def get_profile():
    """Get current police user profile."""
    return jsonify({
        'success': True,
        'user': g.police_user.to_dict(include_sensitive=True),
    }), 200


# ═══════════════════════════════════════════════════════════════════════════
# LOCATION TRACKING & NEAREST STATION
# ═══════════════════════════════════════════════════════════════════════════

@police_bp.route('/incidents/<incident_id>/location', methods=['GET'])
@police_required
def get_incident_location(incident_id):
    """
    Get incident location details with tracking info.
    Includes real-time coordinates if available.
    """
    if not validate_uuid(incident_id):
        return jsonify({'success': False, 'error': 'Invalid incident ID'}), 400
    
    incident = db.session.get(Incident, incident_id)
    if not incident:
        return jsonify({'success': False, 'error': 'Incident not found'}), 404
    
    user = g.police_user
    
    # Jurisdiction check
    if not user.is_admin and incident.location_zone and user.district not in incident.location_zone:
        return jsonify({'success': False, 'error': 'Incident not in your jurisdiction'}), 403
    
    location_data = {
        'incident_id': incident_id,
        'latitude': incident.latitude,
        'longitude': incident.longitude,
        'location_zone': incident.location_zone,
        'cell_tower_id': incident.cell_tower_id,
        'last_updated': incident.updated_at.isoformat() if incident.updated_at else None,
        'tracking_active': incident.status == IncidentStatus.ACTIVE,
    }
    
    # Include assigned station if exists
    extra = incident.extra_data or {}
    if 'assigned_police_station' in extra:
        location_data['assigned_station'] = extra['assigned_police_station']
    
    log_police_action('view_location', 'incident', incident_id)
    
    return jsonify({
        'success': True,
        'location': location_data,
    }), 200


@police_bp.route('/incidents/<incident_id>/update-location', methods=['POST'])
@police_required
def update_incident_location(incident_id):
    """
    Update incident location (from mobile app tracking).
    Police officers can also update location during response.
    """
    if not validate_uuid(incident_id):
        return jsonify({'success': False, 'error': 'Invalid incident ID'}), 400
    
    incident = db.session.get(Incident, incident_id)
    if not incident:
        return jsonify({'success': False, 'error': 'Incident not found'}), 404
    
    data = request.get_json(silent=True) or {}
    latitude = data.get('latitude')
    longitude = data.get('longitude')
    
    if latitude is None or longitude is None:
        return jsonify({'success': False, 'error': 'Latitude and longitude required'}), 400
    
    # Update coordinates
    incident.latitude = float(latitude)
    incident.longitude = float(longitude)
    
    # Update location zone via reverse geocode
    try:
        from ..services.location_service import reverse_geocode
        incident.location_zone = reverse_geocode(latitude, longitude)
    except Exception as e:
        logger.warning(f"Reverse geocode failed: {e}")
    
    db.session.commit()
    
    log_police_action('update_location', 'incident', incident_id, {
        'latitude': latitude,
        'longitude': longitude,
    })
    
    return jsonify({
        'success': True,
        'message': 'Location updated',
        'location': {
            'latitude': incident.latitude,
            'longitude': incident.longitude,
            'location_zone': incident.location_zone,
        }
    }), 200


@police_bp.route('/nearest-stations', methods=['GET'])
@police_required
def get_nearest_stations():
    """
    Find nearest police stations to given coordinates.
    
    Query params:
    - lat: latitude (required)
    - lng: longitude (required)
    - radius: search radius in meters (default 5000)
    - limit: max results (default 5)
    - details: include phone/hours (default false)
    """
    lat = request.args.get('lat', type=float)
    lng = request.args.get('lng', type=float)
    radius = request.args.get('radius', 5000, type=int)
    limit = min(request.args.get('limit', 5, type=int), 20)
    include_details = request.args.get('details', 'false').lower() == 'true'
    
    if lat is None or lng is None:
        return jsonify({'success': False, 'error': 'lat and lng parameters required'}), 400
    
    result = find_nearest_police_stations(
        latitude=lat,
        longitude=lng,
        radius_m=radius,
        limit=limit,
        include_details=include_details,
    )
    
    log_police_action('search_stations', details={'lat': lat, 'lng': lng})
    
    return jsonify(result), 200


@police_bp.route('/incidents/<incident_id>/assign-station', methods=['POST'])
@police_required
def assign_station_to_incident(incident_id):
    """
    Assign nearest police station to an incident.
    Auto-selects based on incident coordinates using Google Places API.
    """
    if not validate_uuid(incident_id):
        return jsonify({'success': False, 'error': 'Invalid incident ID'}), 400
    
    user = g.police_user
    if not user.can_assign_cases and not user.is_admin:
        return jsonify({'success': False, 'error': 'Permission denied'}), 403
    
    result = assign_nearest_station_to_incident(incident_id)
    
    if result.get('success'):
        log_police_action('assign_station', 'incident', incident_id, result.get('assigned_station'))
    
    return jsonify(result), 200 if result.get('success') else 400


# ═══════════════════════════════════════════════════════════════════════════
# BLOCKCHAIN EVIDENCE ACCESS
# ═══════════════════════════════════════════════════════════════════════════

@police_bp.route('/incidents/<incident_id>/blockchain-evidence', methods=['GET'])
@police_required
def get_blockchain_evidence(incident_id):
    """
    Get blockchain-verified evidence package for an incident.
    This is the renamed FIR compilation - accessible only to police/government.
    """
    if not validate_uuid(incident_id):
        return jsonify({'success': False, 'error': 'Invalid incident ID'}), 400
    
    user = g.police_user
    if not user.can_view_evidence:
        return jsonify({'success': False, 'error': 'Permission denied'}), 403
    
    incident = db.session.get(Incident, incident_id)
    if not incident:
        return jsonify({'success': False, 'error': 'Incident not found'}), 404
    
    # Jurisdiction check
    if not user.is_admin and incident.location_zone and user.district not in incident.location_zone:
        return jsonify({'success': False, 'error': 'Incident not in your jurisdiction'}), 403
    
    # Compile blockchain evidence package (formerly FIR)
    package = compile_fir_package(incident_id)
    if not package:
        return jsonify({'success': False, 'error': 'Failed to compile evidence package'}), 500
    
    # Rename for clarity
    evidence_package = {
        'package_id': package['fir_number'],  # Keep format but rename
        'incident': package['incident'],
        'user': package['user'],
        'evidence_count': package['evidence_count'],
        'verified_evidence': package['verified_evidence'],
        'tampered_evidence': package['tampered_evidence'],
        'blockchain': package['blockchain'],
        'chain_hash': package['chain_hash'],
        'court_admissible': package['court_admissible'],
        'timeline': package['timeline'],
        'compiled_at': package['compiled_at'],
    }
    
    log_police_action('view_blockchain_evidence', 'incident', incident_id)
    
    return jsonify({
        'success': True,
        'blockchain_evidence': evidence_package,
    }), 200


@police_bp.route('/incidents/<incident_id>/blockchain-evidence/document', methods=['GET'])
@police_required
def get_evidence_document(incident_id):
    """
    Render blockchain evidence as a printable HTML document.
    For official record-keeping and court submission.
    """
    if not validate_uuid(incident_id):
        return jsonify({'success': False, 'error': 'Invalid incident ID'}), 400
    
    user = g.police_user
    if not user.can_download_reports:
        return jsonify({'success': False, 'error': 'Permission denied'}), 403
    
    incident = db.session.get(Incident, incident_id)
    if not incident:
        return jsonify({'success': False, 'error': 'Incident not found'}), 404
    
    package = compile_fir_package(incident_id)
    if not package:
        return jsonify({'success': False, 'error': 'Failed to compile evidence package'}), 500
    
    inc = package['incident']
    
    template_incident = {
        'id': inc['id'],
        'zone': inc.get('location_zone') or 'Not recorded',
        'trigger_type': inc.get('trigger_type', 'unknown').replace('_', ' ').title(),
        'status': inc.get('status', 'unknown'),
        'latitude': inc.get('latitude'),
        'longitude': inc.get('longitude'),
        'created_at': inc.get('created_at', ''),
        'timeline': package['timeline'],
    }
    
    all_evidence = package['verified_evidence'] + package['tampered_evidence']
    template_evidence = [
        {
            'type': e.get('type', 'unknown'),
            'sha256': e.get('sha256_hash', ''),
            'timestamp': e.get('timestamp', ''),
            'status': e.get('integrity', 'unknown'),
        }
        for e in sorted(all_evidence, key=lambda x: x.get('timestamp') or '')
    ]
    
    log_police_action('download_evidence_document', 'incident', incident_id)
    
    return render_template(
        'emails/fir_report.html',
        generated_at=datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC'),
        fir_number=package['fir_number'],
        incident=template_incident,
        evidence_list=template_evidence,
        court_admissible=package['court_admissible'],
        blockchain=package['blockchain'],
        user=package['user'],
        alerts_sent=package['alerts_sent'],
    )


@police_bp.route('/incidents/<incident_id>/verify-evidence', methods=['GET'])
@police_required
def verify_incident_evidence(incident_id):
    """
    Verify all evidence for an incident against blockchain.
    Returns detailed verification status for each piece of evidence.
    """
    if not validate_uuid(incident_id):
        return jsonify({'success': False, 'error': 'Invalid incident ID'}), 400
    
    user = g.police_user
    if not user.can_view_evidence:
        return jsonify({'success': False, 'error': 'Permission denied'}), 403
    
    incident = db.session.get(Incident, incident_id)
    if not incident:
        return jsonify({'success': False, 'error': 'Incident not found'}), 404
    
    from ..services.blockchain_service import BlockchainService
    
    evidence_list = Evidence.query.filter_by(incident_id=incident_id).all()
    if not evidence_list:
        return jsonify({'success': False, 'error': 'No evidence found'}), 404
    
    results = []
    for ev in evidence_list:
        result = BlockchainService.verify_evidence(ev.id, ev.sha256_hash)
        results.append({
            'evidence_id': ev.id,
            'type': ev.type.value if ev.type else 'unknown',
            'sha256_hash': ev.sha256_hash,
            'verified': result.get('verified', False),
            'on_chain': result.get('on_chain', False),
            'block_index': result.get('block_index'),
            'timestamp': ev.timestamp.isoformat() if ev.timestamp else None,
        })
    
    all_verified = all(r.get('verified', False) for r in results)
    
    log_police_action('verify_evidence', 'incident', incident_id)
    
    return jsonify({
        'success': True,
        'incident_id': incident_id,
        'total_evidence': len(results),
        'all_verified': all_verified,
        'court_admissible': all_verified and len(results) > 0,
        'evidence_verification': results,
    }), 200


# ═══════════════════════════════════════════════════════════════════════════
# INCIDENTS LISTING (Police-specific view)
# ═══════════════════════════════════════════════════════════════════════════

@police_bp.route('/incidents', methods=['GET'])
@police_required
def list_incidents():
    """
    List incidents for police portal with location and station info.
    """
    user = g.police_user
    
    page = request.args.get('page', 1, type=int)
    per_page = min(request.args.get('per_page', 20, type=int), 100)
    status = request.args.get('status')
    
    query = Incident.query
    
    # Filter by jurisdiction (district) unless admin
    if not user.is_admin:
        query = query.filter(Incident.location_zone.contains(user.district))
    
    if status:
        try:
            query = query.filter(Incident.status == IncidentStatus(status))
        except ValueError:
            pass
    
    # Active incidents first, then by creation date
    query = query.order_by(
        (Incident.status == IncidentStatus.ACTIVE).desc(),
        Incident.created_at.desc()
    )
    
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    
    incidents = []
    for inc in pagination.items:
        inc_dict = inc.to_dict()
        inc_dict['has_coordinates'] = inc.latitude is not None and inc.longitude is not None
        
        # Include assigned station
        extra = inc.extra_data or {}
        inc_dict['assigned_station'] = extra.get('assigned_police_station')
        
        # Check user's assignment
        assignment = GovCaseAssignment.query.filter_by(
            incident_id=inc.id,
            gov_user_id=user.id
        ).first()
        inc_dict['my_assignment'] = assignment.to_dict() if assignment else None
        
        incidents.append(inc_dict)
    
    log_police_action('list_incidents', details={'page': page})
    
    return jsonify({
        'success': True,
        'incidents': incidents,
        'total': pagination.total,
        'page': page,
        'per_page': per_page,
        'pages': pagination.pages,
    }), 200


# ═══════════════════════════════════════════════════════════════════════════
# DASHBOARD
# ═══════════════════════════════════════════════════════════════════════════

@police_bp.route('/dashboard/stats', methods=['GET'])
@police_required
def dashboard_stats():
    """Get police portal dashboard statistics."""
    user = g.police_user
    
    base_query = Incident.query
    if not user.is_admin:
        base_query = base_query.filter(Incident.location_zone.contains(user.district))
    
    total_incidents = base_query.count()
    active_sos = base_query.filter(Incident.status == IncidentStatus.ACTIVE).count()
    
    today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    incidents_today = base_query.filter(Incident.created_at >= today_start).count()
    
    my_active = GovCaseAssignment.query.filter_by(
        gov_user_id=user.id,
        status='in_progress'
    ).count()
    
    pending = GovCaseAssignment.query.filter_by(
        gov_user_id=user.id,
        status='assigned'
    ).count()
    
    log_police_action('view_dashboard')
    
    return jsonify({
        'success': True,
        'stats': {
            'total_incidents': total_incidents,
            'active_sos': active_sos,
            'incidents_today': incidents_today,
            'my_active_cases': my_active,
            'pending_assignments': pending,
            'jurisdiction': user.district,
            'station': user.station_name,
        }
    }), 200

# Template views are defined at lines 87-97
