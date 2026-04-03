"""Dashboard view routes – serves HTML templates."""
from flask import Blueprint, render_template

views_bp = Blueprint('views', __name__)


@views_bp.route('/')
def root():
    """Unified RAKSHA landing page with all portals."""
    return render_template('index.html')


@views_bp.route('/login')
def login():
    """Login page."""
    return render_template('dashboard/login.html')


@views_bp.route('/dashboard')
def dashboard():
    """Main dashboard page."""
    return render_template('dashboard/index.html', active_page='dashboard')


@views_bp.route('/incidents')
def incidents():
    """Incidents list page."""
    return render_template('dashboard/incidents.html', active_page='incidents')


@views_bp.route('/incidents/<incident_id>')
def incident_detail(incident_id):
    """Incident detail page."""
    return render_template(
        'dashboard/incident_detail.html',
        active_page='incidents',
        incident_id=incident_id,
    )


@views_bp.route('/heatmap')
def heatmap():
    """Live heatmap page."""
    return render_template('dashboard/heatmap.html', active_page='heatmap')


@views_bp.route('/evidence')
def evidence():
    """Evidence vault page."""
    return render_template('dashboard/evidence.html', active_page='evidence')


@views_bp.route('/partners')
def partners():
    """NGO partners page."""
    return render_template('dashboard/partners.html', active_page='partners')


@views_bp.route('/abuse-flags')
def abuse_flags():
    """Abuse flags moderation page."""
    return render_template('dashboard/incidents.html', active_page='abuse_flags')


@views_bp.route('/blockchain')
def blockchain():
    """Blockchain explorer page."""
    return render_template('dashboard/blockchain.html', active_page='blockchain')


# ═══════════════════════════════════════════════════════════════════════════
# GOVERNMENT PORTAL ROUTES
# ═══════════════════════════════════════════════════════════════════════════

@views_bp.route('/govt/')
def govt_portal():
    """Government portal landing."""
    return render_template('govt/login.html')


@views_bp.route('/govt/dashboard')
def govt_dashboard():
    """Government dashboard."""
    return render_template('govt/dashboard.html', active_page='dashboard')


@views_bp.route('/govt/incidents')
def govt_incidents():
    """Government incidents list."""
    return render_template('govt/incidents.html', active_page='incidents')


@views_bp.route('/govt/assignments')
def govt_assignments():
    """Government case assignments."""
    return render_template('govt/assignments.html', active_page='assignments')


@views_bp.route('/govt/reports')
def govt_reports():
    """Government reports."""
    return render_template('govt/reports.html', active_page='reports')


@views_bp.route('/govt/heatmap')
def govt_heatmap():
    """Government heatmap view."""
    return render_template('govt/heatmap.html', active_page='heatmap')


@views_bp.route('/govt/settings')
def govt_settings():
    """Government user settings."""
    return render_template('govt/settings.html', active_page='settings')


# ═══════════════════════════════════════════════════════════════════════════
# NGO PORTAL ROUTES
# ═══════════════════════════════════════════════════════════════════════════

@views_bp.route('/ngo/')
def ngo_portal():
    """NGO portal landing."""
    return render_template('ngo/login.html')


@views_bp.route('/ngo/dashboard')
def ngo_dashboard():
    """NGO dashboard."""
    return render_template('ngo/dashboard.html', active_page='dashboard')


@views_bp.route('/ngo/cases')
def ngo_cases():
    """NGO available cases."""
    return render_template('ngo/available_cases.html', active_page='cases')


@views_bp.route('/ngo/interventions')
def ngo_interventions():
    """NGO interventions."""
    return render_template('ngo/interventions.html', active_page='interventions')


@views_bp.route('/ngo/team')
def ngo_team():
    """NGO team management."""
    return render_template('ngo/team.html', active_page='team')


@views_bp.route('/ngo/organization')
def ngo_organization():
    """NGO organization settings."""
    return render_template('ngo/organization.html', active_page='organization')


@views_bp.route('/ngo/settings')
def ngo_settings():
    """NGO user settings."""
    return render_template('ngo/settings.html', active_page='settings')
