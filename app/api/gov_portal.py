"""
RAKSHA Government Portal API.
Authentication and case management for government officials.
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
from ..models.gov_user import GovUser, GovDepartment, GovRank, GovCaseAssignment, GovActionLog
from ..models.incident import Incident, IncidentStatus
from ..models.evidence import Evidence

logger = logging.getLogger(__name__)

gov_bp = Blueprint('gov_portal', __name__)


# ═══════════════════════════════════════════════════════════════════════════
# DECORATORS
# ═══════════════════════════════════════════════════════════════════════════

def gov_required(fn):
    """Decorator to require government user authentication."""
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
        
        g.gov_user = gov_user
        return fn(*args, **kwargs)
    return wrapper


def log_action(action, resource_type=None, resource_id=None, details=None):
    """Log government portal action for audit trail."""
    try:
        log = GovActionLog(
            gov_user_id=g.gov_user.id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details=details,
            ip_address=request.remote_addr,
            user_agent=request.user_agent.string[:500] if request.user_agent else None,
        )
        db.session.add(log)
        db.session.commit()
    except Exception as e:
        logger.error(f"Failed to log action: {e}")


# ═══════════════════════════════════════════════════════════════════════════
# AUTHENTICATION
# ═══════════════════════════════════════════════════════════════════════════

@gov_bp.route('/auth/register', methods=['POST'])
@limiter.limit("5/minute")
def register():
    """
    Register a new government official account.
    Account requires admin verification before access.
    
    Request:
    {
        "name": "Inspector Sharma",
        "email": "sharma@police.gov.in",
        "phone": "+919876543210",
        "password": "SecurePassword123!",
        "employee_id": "DL-POL-12345",
        "department": "police",
        "rank": "inspector",
        "designation": "Station House Officer",
        "state": "Delhi",
        "district": "Central Delhi",
        "station_name": "Connaught Place PS"
    }
    """
    data = request.get_json(silent=True) or {}
    
    required = ['name', 'email', 'phone', 'password', 'employee_id', 'department', 'state', 'district']
    missing = [f for f in required if not data.get(f)]
    if missing:
        return jsonify({'success': False, 'error': f'Missing required fields: {", ".join(missing)}'}), 400
    
    # Validate department
    try:
        department = GovDepartment(data['department'])
    except ValueError:
        valid_depts = [d.value for d in GovDepartment]
        return jsonify({'success': False, 'error': f'Invalid department. Valid: {valid_depts}'}), 400
    
    # Validate rank if provided
    rank = GovRank.OFFICER
    if data.get('rank'):
        try:
            rank = GovRank(data['rank'])
        except ValueError:
            pass
    
    # Check for existing user
    if GovUser.query.filter_by(email=data['email']).first():
        return jsonify({'success': False, 'error': 'Email already registered'}), 409
    
    if GovUser.query.filter_by(employee_id=data['employee_id']).first():
        return jsonify({'success': False, 'error': 'Employee ID already registered'}), 409
    
    # Create user
    gov_user = GovUser(
        name=data['name'],
        email=data['email'],
        phone=data['phone'],
        employee_id=data['employee_id'],
        department=department,
        rank=rank,
        designation=data.get('designation'),
        state=data['state'],
        district=data['district'],
        station_name=data.get('station_name'),
        is_verified=False,  # Requires admin verification
    )
    gov_user.set_password(data['password'])
    
    db.session.add(gov_user)
    db.session.commit()
    
    logger.info(f"New government user registered: {gov_user.employee_id}")
    
    return jsonify({
        'success': True,
        'message': 'Registration successful. Pending admin verification.',
        'user': gov_user.to_dict(),
    }), 201


@gov_bp.route('/auth/login', methods=['POST'])
@limiter.limit("10/minute")
def login():
    """
    Government official login.
    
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
        logger.warning(f"Failed login attempt for: {email}")
        return jsonify({'success': False, 'error': 'Invalid credentials'}), 401
    
    if not gov_user.is_active:
        return jsonify({'success': False, 'error': 'Account is deactivated'}), 403
    
    if not gov_user.is_verified:
        return jsonify({'success': False, 'error': 'Account pending verification. Contact administrator.'}), 403
    
    # Update login info
    gov_user.last_login = datetime.now(timezone.utc)
    gov_user.last_login_ip = request.remote_addr
    db.session.commit()
    
    # Create JWT with user_type claim
    access_token = create_access_token(
        identity=str(gov_user.id),
        additional_claims={'user_type': 'gov', 'department': gov_user.department.value}
    )
    
    logger.info(f"Government user logged in: {gov_user.employee_id}")
    
    return jsonify({
        'success': True,
        'token': access_token,
        'user': gov_user.to_dict(),
    }), 200


@gov_bp.route('/auth/me', methods=['GET'])
@gov_required
def get_profile():
    """Get current government user profile."""
    return jsonify({
        'success': True,
        'user': g.gov_user.to_dict(include_sensitive=True),
    }), 200


@gov_bp.route('/auth/change-password', methods=['POST'])
@gov_required
@limiter.limit("5/minute")
def change_password():
    """Change password for government user."""
    data = request.get_json(silent=True) or {}
    current_password = data.get('current_password', '')
    new_password = data.get('new_password', '')
    
    if not current_password or not new_password:
        return jsonify({'success': False, 'error': 'Current and new password required'}), 400
    
    if len(new_password) < 8:
        return jsonify({'success': False, 'error': 'Password must be at least 8 characters'}), 400
    
    if not g.gov_user.check_password(current_password):
        return jsonify({'success': False, 'error': 'Current password is incorrect'}), 401
    
    g.gov_user.set_password(new_password)
    db.session.commit()
    
    log_action('change_password')
    
    return jsonify({'success': True, 'message': 'Password changed successfully'}), 200


# ═══════════════════════════════════════════════════════════════════════════
# DASHBOARD & STATISTICS
# ═══════════════════════════════════════════════════════════════════════════

@gov_bp.route('/dashboard/stats', methods=['GET'])
@gov_required
def dashboard_stats():
    """Get dashboard statistics for government portal."""
    user = g.gov_user
    
    # Base query - filter by jurisdiction
    base_query = Incident.query
    if not user.is_admin:
        base_query = base_query.filter(Incident.zone == user.district)
    
    # Calculate stats
    total_incidents = base_query.count()
    active_sos = base_query.filter(Incident.status == IncidentStatus.ACTIVE).count()
    resolved_today = base_query.filter(
        Incident.status == IncidentStatus.RESOLVED,
        Incident.resolved_at >= datetime.now(timezone.utc).replace(hour=0, minute=0, second=0)
    ).count()
    
    # My assignments
    my_assignments = GovCaseAssignment.query.filter_by(
        gov_user_id=user.id,
        status='in_progress'
    ).count()
    
    pending_assignments = GovCaseAssignment.query.filter_by(
        gov_user_id=user.id,
        status='assigned'
    ).count()
    
    log_action('view_dashboard')
    
    return jsonify({
        'success': True,
        'stats': {
            'total_incidents': total_incidents,
            'active_sos': active_sos,
            'resolved_today': resolved_today,
            'my_active_cases': my_assignments,
            'pending_assignments': pending_assignments,
            'jurisdiction': user.district,
            'department': user.department.value,
        }
    }), 200


# ═══════════════════════════════════════════════════════════════════════════
# INCIDENTS
# ═══════════════════════════════════════════════════════════════════════════

@gov_bp.route('/incidents', methods=['GET'])
@gov_required
def list_incidents():
    """
    List incidents in jurisdiction.
    
    Query params:
    - status: active, resolved, reviewing, etc.
    - priority: high, normal, low
    - page: page number
    - per_page: items per page
    """
    user = g.gov_user
    
    page = request.args.get('page', 1, type=int)
    per_page = min(request.args.get('per_page', 20, type=int), 100)
    status = request.args.get('status')
    priority = request.args.get('priority')
    
    # Base query - filter by jurisdiction unless admin
    query = Incident.query
    if not user.is_admin:
        query = query.filter(Incident.zone == user.district)
    
    # Apply filters
    if status:
        try:
            query = query.filter(Incident.status == IncidentStatus(status))
        except ValueError:
            pass
    
    # Order by urgency
    query = query.order_by(
        Incident.status == IncidentStatus.ACTIVE,
        Incident.created_at.desc()
    )
    
    # Paginate
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    
    incidents = []
    for inc in pagination.items:
        inc_dict = inc.to_dict()
        # Check if assigned to this user
        assignment = GovCaseAssignment.query.filter_by(
            incident_id=inc.id,
            gov_user_id=user.id
        ).first()
        inc_dict['my_assignment'] = assignment.to_dict() if assignment else None
        incidents.append(inc_dict)
    
    log_action('list_incidents', details={'page': page, 'status': status})
    
    return jsonify({
        'success': True,
        'incidents': incidents,
        'total': pagination.total,
        'page': page,
        'per_page': per_page,
        'pages': pagination.pages,
    }), 200


@gov_bp.route('/incidents/<incident_id>', methods=['GET'])
@gov_required
def get_incident(incident_id):
    """Get detailed incident information."""
    user = g.gov_user
    
    incident = db.session.get(Incident, incident_id)
    if not incident:
        return jsonify({'success': False, 'error': 'Incident not found'}), 404
    
    # Check jurisdiction
    if not user.is_admin and incident.zone != user.district:
        return jsonify({'success': False, 'error': 'Incident not in your jurisdiction'}), 403
    
    # Get related data
    incident_data = incident.to_dict()
    
    # Get evidence if permitted
    if user.can_view_evidence:
        evidence = Evidence.query.filter_by(incident_id=incident_id).all()
        incident_data['evidence'] = [e.to_dict() for e in evidence]
    
    # Get assignments
    assignments = GovCaseAssignment.query.filter_by(incident_id=incident_id).all()
    incident_data['gov_assignments'] = [a.to_dict() for a in assignments]
    
    log_action('view_incident', 'incident', incident_id)
    
    return jsonify({
        'success': True,
        'incident': incident_data,
    }), 200


@gov_bp.route('/incidents/<incident_id>/status', methods=['PUT'])
@gov_required
def update_incident_status(incident_id):
    """Update incident status."""
    user = g.gov_user
    
    if not user.can_update_status:
        return jsonify({'success': False, 'error': 'Permission denied'}), 403
    
    incident = db.session.get(Incident, incident_id)
    if not incident:
        return jsonify({'success': False, 'error': 'Incident not found'}), 404
    
    if not user.is_admin and incident.zone != user.district:
        return jsonify({'success': False, 'error': 'Incident not in your jurisdiction'}), 403
    
    data = request.get_json(silent=True) or {}
    new_status = data.get('status')
    notes = data.get('notes')
    
    try:
        status_enum = IncidentStatus(new_status)
    except (ValueError, TypeError):
        valid = [s.value for s in IncidentStatus]
        return jsonify({'success': False, 'error': f'Invalid status. Valid: {valid}'}), 400
    
    old_status = incident.status.value
    incident.status = status_enum
    
    if status_enum == IncidentStatus.RESOLVED:
        incident.resolved_at = datetime.now(timezone.utc)
    
    db.session.commit()
    
    log_action('update_incident_status', 'incident', incident_id, {
        'old_status': old_status,
        'new_status': new_status,
        'notes': notes,
    })
    
    return jsonify({
        'success': True,
        'message': 'Status updated',
        'incident': incident.to_dict(),
    }), 200


@gov_bp.route('/incidents/<incident_id>/assign', methods=['POST'])
@gov_required
def assign_incident(incident_id):
    """Assign incident to a government official."""
    user = g.gov_user
    
    if not user.can_assign_cases and not user.is_admin:
        return jsonify({'success': False, 'error': 'Permission denied'}), 403
    
    incident = db.session.get(Incident, incident_id)
    if not incident:
        return jsonify({'success': False, 'error': 'Incident not found'}), 404
    
    data = request.get_json(silent=True) or {}
    assignee_id = data.get('assignee_id', user.id)  # Default to self-assignment
    priority = data.get('priority', 'normal')
    notes = data.get('notes')
    
    # Verify assignee exists
    assignee = db.session.get(GovUser, assignee_id)
    if not assignee:
        return jsonify({'success': False, 'error': 'Assignee not found'}), 404
    
    # Check for existing assignment
    existing = GovCaseAssignment.query.filter_by(
        incident_id=incident_id,
        gov_user_id=assignee_id,
    ).filter(GovCaseAssignment.status.in_(['assigned', 'in_progress'])).first()
    
    if existing:
        return jsonify({'success': False, 'error': 'Already assigned to this user'}), 409
    
    assignment = GovCaseAssignment(
        incident_id=incident_id,
        gov_user_id=assignee_id,
        assigned_by=user.id,
        priority=priority,
        notes=notes,
    )
    
    db.session.add(assignment)
    db.session.commit()
    
    log_action('assign_incident', 'incident', incident_id, {
        'assignee_id': assignee_id,
        'priority': priority,
    })
    
    return jsonify({
        'success': True,
        'message': 'Incident assigned',
        'assignment': assignment.to_dict(),
    }), 201


@gov_bp.route('/assignments', methods=['GET'])
@gov_required
def my_assignments():
    """Get current user's case assignments."""
    user = g.gov_user
    status = request.args.get('status')
    
    query = GovCaseAssignment.query.filter_by(gov_user_id=user.id)
    
    if status:
        query = query.filter_by(status=status)
    
    assignments = query.order_by(GovCaseAssignment.assigned_at.desc()).all()
    
    result = []
    for a in assignments:
        a_dict = a.to_dict()
        a_dict['incident'] = a.incident.to_dict() if a.incident else None
        result.append(a_dict)
    
    return jsonify({
        'success': True,
        'assignments': result,
    }), 200


@gov_bp.route('/assignments/<assignment_id>/accept', methods=['POST'])
@gov_required
def accept_assignment(assignment_id):
    """Accept a case assignment."""
    user = g.gov_user
    
    assignment = db.session.get(GovCaseAssignment, assignment_id)
    if not assignment:
        return jsonify({'success': False, 'error': 'Assignment not found'}), 404
    
    if assignment.gov_user_id != user.id:
        return jsonify({'success': False, 'error': 'Not your assignment'}), 403
    
    assignment.status = 'in_progress'
    assignment.accepted_at = datetime.now(timezone.utc)
    db.session.commit()
    
    log_action('accept_assignment', 'assignment', assignment_id)
    
    return jsonify({
        'success': True,
        'message': 'Assignment accepted',
        'assignment': assignment.to_dict(),
    }), 200


@gov_bp.route('/assignments/<assignment_id>/complete', methods=['POST'])
@gov_required
def complete_assignment(assignment_id):
    """Mark assignment as completed."""
    user = g.gov_user
    
    assignment = db.session.get(GovCaseAssignment, assignment_id)
    if not assignment:
        return jsonify({'success': False, 'error': 'Assignment not found'}), 404
    
    if assignment.gov_user_id != user.id and not user.is_admin:
        return jsonify({'success': False, 'error': 'Not your assignment'}), 403
    
    data = request.get_json(silent=True) or {}
    
    assignment.status = 'completed'
    assignment.completed_at = datetime.now(timezone.utc)
    assignment.notes = data.get('notes', assignment.notes)
    db.session.commit()
    
    log_action('complete_assignment', 'assignment', assignment_id)
    
    return jsonify({
        'success': True,
        'message': 'Assignment completed',
        'assignment': assignment.to_dict(),
    }), 200


# ═══════════════════════════════════════════════════════════════════════════
# REPORTS & ANALYTICS
# ═══════════════════════════════════════════════════════════════════════════

@gov_bp.route('/reports/summary', methods=['GET'])
@gov_required
def reports_summary():
    """Get summary report for jurisdiction."""
    user = g.gov_user
    
    if not user.can_download_reports:
        return jsonify({'success': False, 'error': 'Permission denied'}), 403
    
    # Date range
    from_date = request.args.get('from')
    to_date = request.args.get('to')
    
    query = Incident.query
    if not user.is_admin:
        query = query.filter(Incident.zone == user.district)
    
    if from_date:
        query = query.filter(Incident.created_at >= from_date)
    if to_date:
        query = query.filter(Incident.created_at <= to_date)
    
    total = query.count()
    by_status = {}
    for status in IncidentStatus:
        by_status[status.value] = query.filter(Incident.status == status).count()
    
    by_trigger = {}
    from ..models.incident import TriggerType
    for trigger in TriggerType:
        by_trigger[trigger.value] = query.filter(Incident.trigger_type == trigger).count()
    
    log_action('generate_report', details={'from': from_date, 'to': to_date})
    
    return jsonify({
        'success': True,
        'report': {
            'total_incidents': total,
            'by_status': by_status,
            'by_trigger': by_trigger,
            'jurisdiction': user.district if not user.is_admin else 'All',
            'generated_at': datetime.now(timezone.utc).isoformat(),
        }
    }), 200


# ═══════════════════════════════════════════════════════════════════════════
# ADMIN: USER VERIFICATION
# ═══════════════════════════════════════════════════════════════════════════

@gov_bp.route('/admin/pending-users', methods=['GET'])
@gov_required
def list_pending_users():
    """List users pending verification (admin only)."""
    if not g.gov_user.is_admin:
        return jsonify({'success': False, 'error': 'Admin access required'}), 403
    
    pending = GovUser.query.filter_by(is_verified=False, is_active=True).all()
    
    return jsonify({
        'success': True,
        'users': [u.to_dict() for u in pending],
    }), 200


@gov_bp.route('/admin/verify-user/<user_id>', methods=['POST'])
@gov_required
def verify_user(user_id):
    """Verify a government user account (admin only)."""
    if not g.gov_user.is_admin:
        return jsonify({'success': False, 'error': 'Admin access required'}), 403
    
    target_user = db.session.get(GovUser, user_id)
    if not target_user:
        return jsonify({'success': False, 'error': 'User not found'}), 404
    
    target_user.is_verified = True
    target_user.verified_by = g.gov_user.id
    target_user.verified_at = datetime.now(timezone.utc)
    db.session.commit()
    
    log_action('verify_user', 'gov_user', user_id)
    
    return jsonify({
        'success': True,
        'message': 'User verified successfully',
        'user': target_user.to_dict(),
    }), 200


# ═══════════════════════════════════════════════════════════════════════════
# TEMPLATE VIEWS (Server-side rendered pages)
# ═══════════════════════════════════════════════════════════════════════════

from flask import render_template, redirect, url_for

@gov_bp.route('/login')
def gov_login():
    """Government portal login page."""
    return render_template('gov/login.html')


@gov_bp.route('/logout')
def gov_logout():
    """Government portal logout (client-side clears token)."""
    return redirect(url_for('gov_portal.gov_login'))


@gov_bp.route('/dashboard')
def gov_dashboard():
    """Government portal dashboard."""
    return render_template('gov/dashboard.html', active_page='dashboard')


@gov_bp.route('/incidents')
def gov_incidents():
    """Government portal incidents page."""
    return render_template('gov/incidents.html', active_page='incidents')


@gov_bp.route('/assignments')
def gov_assignments():
    """Government portal case assignments page."""
    return render_template('gov/assignments.html', active_page='assignments')


@gov_bp.route('/reports')
def gov_reports():
    """Government portal reports page."""
    return render_template('gov/reports.html', active_page='reports')


@gov_bp.route('/heatmap')
def gov_heatmap():
    """Government portal incident map/heatmap page."""
    return render_template('gov/heatmap.html', active_page='heatmap')


@gov_bp.route('/settings')
def gov_settings():
    """Government portal settings page."""
    return render_template('gov/settings.html', active_page='settings')


@gov_bp.route('/admin')
def gov_admin():
    """Government portal admin page for user verification."""
    return render_template('gov/admin.html', active_page='admin')


# ═══════════════════════════════════════════════════════════════════════════
# BOOTSTRAP ADMIN (One-time setup)
# ═══════════════════════════════════════════════════════════════════════════

@gov_bp.route('/bootstrap-admin', methods=['POST'])
@limiter.limit("3/hour")
def bootstrap_admin():
    """
    Create the first admin user if none exists.
    This endpoint only works when NO admin users exist.
    """
    import os
    from werkzeug.security import generate_password_hash
    
    # Check if any admin already exists
    existing_admin = GovUser.query.filter_by(is_admin=True).first()
    if existing_admin:
        return jsonify({
            'success': False, 
            'error': 'Admin already exists. Use admin panel to create more admins.'
        }), 403
    
    data = request.get_json(silent=True) or {}
    
    # Require a bootstrap key from environment for security
    bootstrap_key = os.environ.get('ADMIN_BOOTSTRAP_KEY', 'raksha-bootstrap-2026')
    if data.get('bootstrap_key') != bootstrap_key:
        return jsonify({'success': False, 'error': 'Invalid bootstrap key'}), 403
    
    # Validate required fields
    required = ['name', 'email', 'password', 'employee_id']
    for field in required:
        if not data.get(field):
            return jsonify({'success': False, 'error': f'{field} is required'}), 400
    
    # Check email not already used
    if GovUser.query.filter_by(email=data['email'].lower()).first():
        return jsonify({'success': False, 'error': 'Email already registered'}), 400
    
    import uuid
    admin = GovUser(
        id=str(uuid.uuid4()),
        name=data['name'],
        email=data['email'].lower(),
        phone=data.get('phone', ''),
        password_hash=generate_password_hash(data['password']),
        employee_id=data['employee_id'],
        department=GovDepartment.POLICE,
        rank=GovRank.IG,
        state=data.get('state', 'National'),
        district=data.get('district', 'HQ'),
        station_name=data.get('station_name', 'Central Command'),
        is_admin=True,
        is_verified=True,  # Bootstrap admin is auto-verified
        is_active=True,
    )
    
    db.session.add(admin)
    db.session.commit()
    
    logger.info(f"Bootstrap admin created: {admin.email}")
    
    return jsonify({
        'success': True,
        'message': 'Admin account created successfully',
        'user': admin.to_dict(),
    }), 201
