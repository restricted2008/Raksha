"""
RAKSHA NGO Portal API.
Authentication and intervention management for NGO partners.
"""
import logging
from datetime import datetime, timezone
from functools import wraps
from flask import Blueprint, request, jsonify, g
from flask_jwt_extended import (
    create_access_token, jwt_required, get_jwt_identity,
    verify_jwt_in_request, get_jwt
)
from sqlalchemy import or_, and_
from ..extensions import db, limiter
from ..models.ngo_user import (
    NgoOrganization, NgoUser, NgoUserRole, NgoServiceType,
    NgoIntervention, NgoActionLog
)
from ..models.incident import Incident, IncidentStatus

logger = logging.getLogger(__name__)

ngo_bp = Blueprint('ngo_portal', __name__)


# ═══════════════════════════════════════════════════════════════════════════
# DECORATORS
# ═══════════════════════════════════════════════════════════════════════════

def ngo_required(fn):
    """Decorator to require NGO user authentication."""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        verify_jwt_in_request()
        claims = get_jwt()
        
        if claims.get('user_type') != 'ngo':
            return jsonify({'success': False, 'error': 'NGO authentication required'}), 403
        
        user_id = get_jwt_identity()
        ngo_user = db.session.get(NgoUser, user_id)
        
        if not ngo_user:
            return jsonify({'success': False, 'error': 'User not found'}), 404
        
        if not ngo_user.is_active:
            return jsonify({'success': False, 'error': 'Account is deactivated'}), 403
        
        if not ngo_user.is_verified:
            return jsonify({'success': False, 'error': 'Account pending verification'}), 403
        
        g.ngo_user = ngo_user
        g.ngo_org = ngo_user.organization
        return fn(*args, **kwargs)
    return wrapper


def org_admin_required(fn):
    """Decorator to require NGO organization admin."""
    @wraps(fn)
    @ngo_required
    def wrapper(*args, **kwargs):
        if not g.ngo_user.is_org_admin:
            return jsonify({'success': False, 'error': 'Organization admin access required'}), 403
        return fn(*args, **kwargs)
    return wrapper


def log_action(action, resource_type=None, resource_id=None, details=None):
    """Log NGO portal action for audit trail."""
    try:
        log = NgoActionLog(
            ngo_user_id=g.ngo_user.id,
            organization_id=g.ngo_org.id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details=details,
            ip_address=request.remote_addr,
        )
        db.session.add(log)
        db.session.commit()
    except Exception as e:
        logger.error(f"Failed to log action: {e}")


# ═══════════════════════════════════════════════════════════════════════════
# ORGANIZATION REGISTRATION
# ═══════════════════════════════════════════════════════════════════════════

@ngo_bp.route('/org/register', methods=['POST'])
@limiter.limit("5/hour")
def register_organization():
    """
    Register a new NGO organization.
    
    Request:
    {
        "organization": {
            "name": "Women Safety Foundation",
            "registration_number": "NGO-DL-12345",
            "email": "contact@wsf.org",
            "phone": "+919876543210",
            "address": "123 Main Street",
            "city": "New Delhi",
            "state": "Delhi",
            "pincode": "110001",
            "services": ["shelter", "counseling", "legal_aid"],
            "has_shelter": true,
            "shelter_capacity": 50
        },
        "admin": {
            "name": "Priya Sharma",
            "email": "priya@wsf.org",
            "phone": "+919876543211",
            "password": "SecurePassword123!"
        }
    }
    """
    data = request.get_json(silent=True) or {}
    org_data = data.get('organization', {})
    admin_data = data.get('admin', {})
    
    # Validate organization fields
    org_required = ['name', 'registration_number', 'email', 'phone', 'address', 'city', 'state', 'pincode']
    org_missing = [f for f in org_required if not org_data.get(f)]
    if org_missing:
        return jsonify({'success': False, 'error': f'Missing organization fields: {", ".join(org_missing)}'}), 400
    
    # Validate admin fields
    admin_required = ['name', 'email', 'phone', 'password']
    admin_missing = [f for f in admin_required if not admin_data.get(f)]
    if admin_missing:
        return jsonify({'success': False, 'error': f'Missing admin fields: {", ".join(admin_missing)}'}), 400
    
    # Check for existing organization
    if NgoOrganization.query.filter_by(registration_number=org_data['registration_number']).first():
        return jsonify({'success': False, 'error': 'Organization already registered'}), 409
    
    if NgoOrganization.query.filter_by(email=org_data['email']).first():
        return jsonify({'success': False, 'error': 'Organization email already registered'}), 409
    
    # Check for existing admin email
    if NgoUser.query.filter_by(email=admin_data['email']).first():
        return jsonify({'success': False, 'error': 'Admin email already registered'}), 409
    
    # Create organization
    organization = NgoOrganization(
        name=org_data['name'],
        registration_number=org_data['registration_number'],
        email=org_data['email'],
        phone=org_data['phone'],
        website=org_data.get('website'),
        address=org_data['address'],
        city=org_data['city'],
        state=org_data['state'],
        pincode=org_data['pincode'],
        coverage_states=org_data.get('coverage_states', [org_data['state']]),
        coverage_districts=org_data.get('coverage_districts'),
        services=org_data.get('services', []),
        has_shelter=org_data.get('has_shelter', False),
        shelter_capacity=org_data.get('shelter_capacity'),
        has_24x7_helpline=org_data.get('has_24x7_helpline', False),
        helpline_number=org_data.get('helpline_number'),
        is_verified=False,
    )
    
    db.session.add(organization)
    db.session.flush()
    
    # Create admin user
    admin_user = NgoUser(
        name=admin_data['name'],
        email=admin_data['email'],
        phone=admin_data['phone'],
        organization_id=organization.id,
        role=NgoUserRole.ADMIN,
        designation='Organization Administrator',
        is_org_admin=True,
        can_manage_org=True,
        can_manage_volunteers=True,
        is_verified=False,
    )
    admin_user.set_password(admin_data['password'])
    
    db.session.add(admin_user)
    db.session.commit()
    
    logger.info(f"New NGO registered: {organization.name} ({organization.registration_number})")
    
    return jsonify({
        'success': True,
        'message': 'Registration successful. Pending verification.',
        'organization': organization.to_dict(),
        'admin': admin_user.to_dict(),
    }), 201


# ═══════════════════════════════════════════════════════════════════════════
# AUTHENTICATION
# ═══════════════════════════════════════════════════════════════════════════

@ngo_bp.route('/auth/login', methods=['POST'])
@limiter.limit("10/minute")
def login():
    """
    NGO user login.
    
    Request: { "email": "...", "password": "..." }
    """
    data = request.get_json(silent=True) or {}
    email = data.get('email', '').strip().lower()
    password = data.get('password', '')
    
    if not email or not password:
        return jsonify({'success': False, 'error': 'Email and password required'}), 400
    
    ngo_user = NgoUser.query.filter_by(email=email).first()
    
    if not ngo_user or not ngo_user.check_password(password):
        logger.warning(f"Failed NGO login attempt for: {email}")
        return jsonify({'success': False, 'error': 'Invalid credentials'}), 401
    
    if not ngo_user.is_active:
        return jsonify({'success': False, 'error': 'Account is deactivated'}), 403
    
    if not ngo_user.is_verified:
        return jsonify({'success': False, 'error': 'Account pending verification'}), 403
    
    if not ngo_user.organization.is_verified:
        return jsonify({'success': False, 'error': 'Organization pending verification'}), 403
    
    # Update login info
    ngo_user.last_login = datetime.now(timezone.utc)
    ngo_user.last_login_ip = request.remote_addr
    db.session.commit()
    
    # Create JWT
    access_token = create_access_token(
        identity=str(ngo_user.id),
        additional_claims={
            'user_type': 'ngo',
            'org_id': ngo_user.organization_id,
            'role': ngo_user.role.value,
        }
    )
    
    logger.info(f"NGO user logged in: {ngo_user.email}")
    
    return jsonify({
        'success': True,
        'token': access_token,
        'user': ngo_user.to_dict(),
        'organization': ngo_user.organization.to_dict(),
    }), 200


@ngo_bp.route('/auth/me', methods=['GET'])
@ngo_required
def get_profile():
    """Get current NGO user profile."""
    return jsonify({
        'success': True,
        'user': g.ngo_user.to_dict(),
        'organization': g.ngo_org.to_dict(),
    }), 200


@ngo_bp.route('/auth/change-password', methods=['POST'])
@ngo_required
@limiter.limit("5/minute")
def change_password():
    """Change password for NGO user."""
    data = request.get_json(silent=True) or {}
    
    if not g.ngo_user.check_password(data.get('current_password', '')):
        return jsonify({'success': False, 'error': 'Current password is incorrect'}), 401
    
    new_password = data.get('new_password', '')
    if len(new_password) < 8:
        return jsonify({'success': False, 'error': 'Password must be at least 8 characters'}), 400
    
    g.ngo_user.set_password(new_password)
    db.session.commit()
    
    log_action('change_password')
    
    return jsonify({'success': True, 'message': 'Password changed successfully'}), 200


# ═══════════════════════════════════════════════════════════════════════════
# DASHBOARD
# ═══════════════════════════════════════════════════════════════════════════

@ngo_bp.route('/dashboard/stats', methods=['GET'])
@ngo_required
def dashboard_stats():
    """Get dashboard statistics for NGO portal."""
    org = g.ngo_org
    user = g.ngo_user
    
    # Interventions stats
    total_interventions = NgoIntervention.query.filter_by(organization_id=org.id).count()
    active_cases = NgoIntervention.query.filter_by(
        organization_id=org.id,
        status='in_progress'
    ).count()
    pending_cases = NgoIntervention.query.filter_by(
        organization_id=org.id,
        status='pending'
    ).count()
    completed_this_month = NgoIntervention.query.filter(
        NgoIntervention.organization_id == org.id,
        NgoIntervention.status == 'completed',
        NgoIntervention.completed_at >= datetime.now(timezone.utc).replace(day=1, hour=0, minute=0, second=0)
    ).count()
    
    # My assignments
    my_cases = NgoIntervention.query.filter_by(
        assigned_user_id=user.id,
        status='in_progress'
    ).count()
    
    # Available cases in coverage area
    available_incidents = Incident.query.filter(
        Incident.status == IncidentStatus.ACTIVE,
        Incident.zone.in_(org.coverage_districts or [])
    ).count() if org.coverage_districts else 0
    
    log_action('view_dashboard')
    
    return jsonify({
        'success': True,
        'stats': {
            'total_interventions': total_interventions,
            'active_cases': active_cases,
            'pending_cases': pending_cases,
            'completed_this_month': completed_this_month,
            'my_active_cases': my_cases,
            'available_incidents': available_incidents,
            'organization_name': org.name,
            'services': org.services,
        }
    }), 200


# ═══════════════════════════════════════════════════════════════════════════
# CASES / INCIDENTS
# ═══════════════════════════════════════════════════════════════════════════

@ngo_bp.route('/cases/available', methods=['GET'])
@ngo_required
def available_cases():
    """List incidents available for NGO intervention in coverage area."""
    org = g.ngo_org
    
    if not org.coverage_districts:
        return jsonify({
            'success': True,
            'incidents': [],
            'message': 'No coverage area configured',
        }), 200
    
    page = request.args.get('page', 1, type=int)
    per_page = min(request.args.get('per_page', 20, type=int), 50)
    
    # Get active incidents in coverage area
    query = Incident.query.filter(
        Incident.status == IncidentStatus.ACTIVE,
        Incident.zone.in_(org.coverage_districts)
    ).order_by(Incident.created_at.desc())
    
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    
    incidents = []
    for inc in pagination.items:
        inc_dict = inc.to_dict()
        # Check if already intervened
        existing = NgoIntervention.query.filter_by(
            incident_id=inc.id,
            organization_id=org.id
        ).first()
        inc_dict['our_intervention'] = existing.to_dict() if existing else None
        incidents.append(inc_dict)
    
    log_action('view_available_cases')
    
    return jsonify({
        'success': True,
        'incidents': incidents,
        'total': pagination.total,
        'page': page,
        'pages': pagination.pages,
    }), 200


@ngo_bp.route('/cases/<incident_id>', methods=['GET'])
@ngo_required
def get_case(incident_id):
    """Get incident details for potential intervention."""
    incident = db.session.get(Incident, incident_id)
    if not incident:
        return jsonify({'success': False, 'error': 'Incident not found'}), 404
    
    incident_data = incident.to_dict()
    
    # Check existing intervention
    intervention = NgoIntervention.query.filter_by(
        incident_id=incident_id,
        organization_id=g.ngo_org.id
    ).first()
    incident_data['our_intervention'] = intervention.to_dict() if intervention else None
    
    log_action('view_case', 'incident', incident_id)
    
    return jsonify({
        'success': True,
        'incident': incident_data,
    }), 200


@ngo_bp.route('/cases/<incident_id>/intervene', methods=['POST'])
@ngo_required
def create_intervention(incident_id):
    """Create an intervention for an incident."""
    if not g.ngo_user.can_accept_cases:
        return jsonify({'success': False, 'error': 'Permission denied'}), 403
    
    incident = db.session.get(Incident, incident_id)
    if not incident:
        return jsonify({'success': False, 'error': 'Incident not found'}), 404
    
    # Check for existing intervention from this org
    existing = NgoIntervention.query.filter_by(
        incident_id=incident_id,
        organization_id=g.ngo_org.id
    ).first()
    
    if existing:
        return jsonify({'success': False, 'error': 'Already intervened in this case'}), 409
    
    data = request.get_json(silent=True) or {}
    
    intervention = NgoIntervention(
        incident_id=incident_id,
        organization_id=g.ngo_org.id,
        assigned_user_id=data.get('assigned_user_id', g.ngo_user.id),
        intervention_type=data.get('intervention_type', 'general'),
        priority=data.get('priority', 'normal'),
        initial_assessment=data.get('initial_assessment'),
        status='pending',
    )
    
    db.session.add(intervention)
    
    # Update org stats
    g.ngo_org.active_cases = (g.ngo_org.active_cases or 0) + 1
    g.ngo_org.total_cases_handled = (g.ngo_org.total_cases_handled or 0) + 1
    
    db.session.commit()
    
    log_action('create_intervention', 'incident', incident_id, {
        'intervention_type': intervention.intervention_type,
    })
    
    return jsonify({
        'success': True,
        'message': 'Intervention created',
        'intervention': intervention.to_dict(),
    }), 201


# ═══════════════════════════════════════════════════════════════════════════
# INTERVENTIONS MANAGEMENT
# ═══════════════════════════════════════════════════════════════════════════

@ngo_bp.route('/interventions', methods=['GET'])
@ngo_required
def list_interventions():
    """List organization's interventions."""
    org = g.ngo_org
    status = request.args.get('status')
    assigned_to = request.args.get('assigned_to')
    page = request.args.get('page', 1, type=int)
    per_page = min(request.args.get('per_page', 20, type=int), 50)
    
    query = NgoIntervention.query.filter_by(organization_id=org.id)
    
    if status:
        query = query.filter_by(status=status)
    
    if assigned_to == 'me':
        query = query.filter_by(assigned_user_id=g.ngo_user.id)
    elif assigned_to:
        query = query.filter_by(assigned_user_id=assigned_to)
    
    query = query.order_by(NgoIntervention.created_at.desc())
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    
    interventions = []
    for i in pagination.items:
        i_dict = i.to_dict()
        i_dict['incident'] = i.incident.to_dict() if i.incident else None
        interventions.append(i_dict)
    
    return jsonify({
        'success': True,
        'interventions': interventions,
        'total': pagination.total,
        'page': page,
        'pages': pagination.pages,
    }), 200


@ngo_bp.route('/interventions/<intervention_id>', methods=['GET'])
@ngo_required
def get_intervention(intervention_id):
    """Get intervention details."""
    intervention = db.session.get(NgoIntervention, intervention_id)
    
    if not intervention:
        return jsonify({'success': False, 'error': 'Intervention not found'}), 404
    
    if intervention.organization_id != g.ngo_org.id:
        return jsonify({'success': False, 'error': 'Not your organization\'s intervention'}), 403
    
    intervention_data = intervention.to_dict()
    intervention_data['incident'] = intervention.incident.to_dict() if intervention.incident else None
    
    return jsonify({
        'success': True,
        'intervention': intervention_data,
    }), 200


@ngo_bp.route('/interventions/<intervention_id>/accept', methods=['POST'])
@ngo_required
def accept_intervention(intervention_id):
    """Accept and start working on an intervention."""
    intervention = db.session.get(NgoIntervention, intervention_id)
    
    if not intervention:
        return jsonify({'success': False, 'error': 'Intervention not found'}), 404
    
    if intervention.organization_id != g.ngo_org.id:
        return jsonify({'success': False, 'error': 'Not your organization\'s intervention'}), 403
    
    intervention.status = 'in_progress'
    intervention.accepted_at = datetime.now(timezone.utc)
    if not intervention.assigned_user_id:
        intervention.assigned_user_id = g.ngo_user.id
    
    db.session.commit()
    
    log_action('accept_intervention', 'intervention', intervention_id)
    
    return jsonify({
        'success': True,
        'message': 'Intervention accepted',
        'intervention': intervention.to_dict(),
    }), 200


@ngo_bp.route('/interventions/<intervention_id>/update', methods=['PUT'])
@ngo_required
def update_intervention(intervention_id):
    """Update intervention progress."""
    if not g.ngo_user.can_update_interventions:
        return jsonify({'success': False, 'error': 'Permission denied'}), 403
    
    intervention = db.session.get(NgoIntervention, intervention_id)
    
    if not intervention:
        return jsonify({'success': False, 'error': 'Intervention not found'}), 404
    
    if intervention.organization_id != g.ngo_org.id:
        return jsonify({'success': False, 'error': 'Not your organization\'s intervention'}), 403
    
    data = request.get_json(silent=True) or {}
    
    # Update fields
    if 'action_taken' in data:
        intervention.action_taken = data['action_taken']
    if 'services_provided' in data:
        intervention.services_provided = data['services_provided']
    if 'referrals_made' in data:
        intervention.referrals_made = data['referrals_made']
    if 'follow_up_required' in data:
        intervention.follow_up_required = data['follow_up_required']
    if 'follow_up_date' in data:
        intervention.follow_up_date = datetime.fromisoformat(data['follow_up_date']) if data['follow_up_date'] else None
    
    db.session.commit()
    
    log_action('update_intervention', 'intervention', intervention_id)
    
    return jsonify({
        'success': True,
        'message': 'Intervention updated',
        'intervention': intervention.to_dict(),
    }), 200


@ngo_bp.route('/interventions/<intervention_id>/complete', methods=['POST'])
@ngo_required
def complete_intervention(intervention_id):
    """Mark intervention as completed."""
    intervention = db.session.get(NgoIntervention, intervention_id)
    
    if not intervention:
        return jsonify({'success': False, 'error': 'Intervention not found'}), 404
    
    if intervention.organization_id != g.ngo_org.id:
        return jsonify({'success': False, 'error': 'Not your organization\'s intervention'}), 403
    
    data = request.get_json(silent=True) or {}
    
    intervention.status = 'completed'
    intervention.completed_at = datetime.now(timezone.utc)
    intervention.outcome = data.get('outcome', intervention.outcome)
    intervention.action_taken = data.get('action_taken', intervention.action_taken)
    
    # Update org stats
    g.ngo_org.active_cases = max(0, (g.ngo_org.active_cases or 1) - 1)
    
    db.session.commit()
    
    log_action('complete_intervention', 'intervention', intervention_id)
    
    return jsonify({
        'success': True,
        'message': 'Intervention completed',
        'intervention': intervention.to_dict(),
    }), 200


# ═══════════════════════════════════════════════════════════════════════════
# ORGANIZATION MANAGEMENT
# ═══════════════════════════════════════════════════════════════════════════

@ngo_bp.route('/org/profile', methods=['GET'])
@ngo_required
def get_org_profile():
    """Get organization profile."""
    return jsonify({
        'success': True,
        'organization': g.ngo_org.to_dict(),
    }), 200


@ngo_bp.route('/org/profile', methods=['PUT'])
@org_admin_required
def update_org_profile():
    """Update organization profile (admin only)."""
    data = request.get_json(silent=True) or {}
    org = g.ngo_org
    
    # Updatable fields
    if 'phone' in data:
        org.phone = data['phone']
    if 'website' in data:
        org.website = data['website']
    if 'address' in data:
        org.address = data['address']
    if 'coverage_states' in data:
        org.coverage_states = data['coverage_states']
    if 'coverage_districts' in data:
        org.coverage_districts = data['coverage_districts']
    if 'services' in data:
        org.services = data['services']
    if 'has_shelter' in data:
        org.has_shelter = data['has_shelter']
    if 'shelter_capacity' in data:
        org.shelter_capacity = data['shelter_capacity']
    if 'has_24x7_helpline' in data:
        org.has_24x7_helpline = data['has_24x7_helpline']
    if 'helpline_number' in data:
        org.helpline_number = data['helpline_number']
    
    db.session.commit()
    
    log_action('update_org_profile')
    
    return jsonify({
        'success': True,
        'message': 'Organization profile updated',
        'organization': org.to_dict(),
    }), 200


@ngo_bp.route('/org/users', methods=['GET'])
@ngo_required
def list_org_users():
    """List organization users."""
    users = NgoUser.query.filter_by(organization_id=g.ngo_org.id).all()
    return jsonify({
        'success': True,
        'users': [u.to_dict() for u in users],
    }), 200


@ngo_bp.route('/org/users', methods=['POST'])
@org_admin_required
def add_org_user():
    """Add a new user to organization (admin only)."""
    data = request.get_json(silent=True) or {}
    
    required = ['name', 'email', 'phone', 'password']
    missing = [f for f in required if not data.get(f)]
    if missing:
        return jsonify({'success': False, 'error': f'Missing fields: {", ".join(missing)}'}), 400
    
    if NgoUser.query.filter_by(email=data['email']).first():
        return jsonify({'success': False, 'error': 'Email already registered'}), 409
    
    role = NgoUserRole.FIELD_WORKER
    if data.get('role'):
        try:
            role = NgoUserRole(data['role'])
        except ValueError:
            pass
    
    new_user = NgoUser(
        name=data['name'],
        email=data['email'],
        phone=data['phone'],
        organization_id=g.ngo_org.id,
        role=role,
        designation=data.get('designation'),
        is_verified=True,  # Admin adding = auto-verified
        is_org_admin=data.get('is_org_admin', False),
    )
    new_user.set_password(data['password'])
    
    db.session.add(new_user)
    db.session.commit()
    
    log_action('add_org_user', 'ngo_user', new_user.id)
    
    return jsonify({
        'success': True,
        'message': 'User added',
        'user': new_user.to_dict(),
    }), 201


@ngo_bp.route('/org/users/<user_id>', methods=['DELETE'])
@org_admin_required
def remove_org_user(user_id):
    """Deactivate an organization user (admin only)."""
    target_user = db.session.get(NgoUser, user_id)
    
    if not target_user:
        return jsonify({'success': False, 'error': 'User not found'}), 404
    
    if target_user.organization_id != g.ngo_org.id:
        return jsonify({'success': False, 'error': 'User not in your organization'}), 403
    
    if target_user.id == g.ngo_user.id:
        return jsonify({'success': False, 'error': 'Cannot deactivate yourself'}), 400
    
    target_user.is_active = False
    db.session.commit()
    
    log_action('deactivate_org_user', 'ngo_user', user_id)
    
    return jsonify({
        'success': True,
        'message': 'User deactivated',
    }), 200


# ═══════════════════════════════════════════════════════════════════════════
# REPORTS
# ═══════════════════════════════════════════════════════════════════════════

@ngo_bp.route('/reports/summary', methods=['GET'])
@ngo_required
def reports_summary():
    """Get summary report for organization."""
    if not g.ngo_user.can_view_reports:
        return jsonify({'success': False, 'error': 'Permission denied'}), 403
    
    org = g.ngo_org
    
    # Intervention stats by status
    by_status = {}
    for status in ['pending', 'in_progress', 'completed', 'referred']:
        by_status[status] = NgoIntervention.query.filter_by(
            organization_id=org.id,
            status=status
        ).count()
    
    # By intervention type
    from sqlalchemy import func
    by_type = db.session.query(
        NgoIntervention.intervention_type,
        func.count(NgoIntervention.id)
    ).filter_by(organization_id=org.id).group_by(
        NgoIntervention.intervention_type
    ).all()
    
    by_type_dict = {t: c for t, c in by_type}
    
    log_action('generate_report')
    
    return jsonify({
        'success': True,
        'report': {
            'total_interventions': org.total_cases_handled,
            'active_cases': org.active_cases,
            'by_status': by_status,
            'by_type': by_type_dict,
            'organization': org.name,
            'generated_at': datetime.now(timezone.utc).isoformat(),
        }
    }), 200


# ═══════════════════════════════════════════════════════════════════════════
# TEMPLATE VIEWS (Server-side rendered pages)
# ═══════════════════════════════════════════════════════════════════════════

from flask import render_template, redirect, url_for

@ngo_bp.route('/login')
def ngo_login():
    """NGO portal login page."""
    return render_template('ngo/login.html')


@ngo_bp.route('/logout')
def ngo_logout():
    """NGO portal logout."""
    return redirect(url_for('ngo_portal.ngo_login'))


@ngo_bp.route('/dashboard')
def ngo_dashboard():
    """NGO portal dashboard."""
    return render_template('ngo/dashboard.html', active_page='dashboard')


@ngo_bp.route('/cases/available-page')
def ngo_available_cases():
    """NGO portal available cases page."""
    return render_template('ngo/available_cases.html', active_page='available')


@ngo_bp.route('/interventions-page')
def ngo_interventions():
    """NGO portal interventions page."""
    return render_template('ngo/interventions.html', active_page='interventions')


@ngo_bp.route('/team')
def ngo_team():
    """NGO portal team management page."""
    return render_template('ngo/team.html', active_page='team')


@ngo_bp.route('/organization')
def ngo_org_settings():
    """NGO portal organization settings page."""
    return render_template('ngo/organization.html', active_page='org_settings')


@ngo_bp.route('/settings')
def ngo_settings():
    """NGO portal user settings page."""
    return render_template('ngo/settings.html', active_page='settings')
