"""Dashboard view routes – serves HTML templates."""
from flask import Blueprint, render_template

views_bp = Blueprint('views', __name__)


@views_bp.route('/')
def root():
    """Redirect root to dashboard."""
    return render_template('dashboard/login.html')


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
