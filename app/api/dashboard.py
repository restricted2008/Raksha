import logging
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from ..extensions import db
from ..models import Incident, AbuseFlag, User, IncidentStatus
from ..models.permissions import Permission
from ..services.permissions_service import PermissionsService
from ..utils.helpers import paginate_query
from ..utils.decorators import admin_required, permission_required
from ..utils.validators import validate_uuid

logger = logging.getLogger(__name__)

dashboard_bp = Blueprint('dashboard', __name__)


@dashboard_bp.route('/stats', methods=['GET'])
@jwt_required()
@permission_required(['admin_dashboard', 'sos_view_all'])
def get_stats():
    """Get dashboard statistics."""
    total = Incident.query.count()
    active = Incident.query.filter_by(status=IncidentStatus.ACTIVE).count()
    resolved = Incident.query.filter_by(status=IncidentStatus.RESOLVED).count()
    false_alarms = Incident.query.filter_by(status=IncidentStatus.FALSE_ALARM).count()
    total_users = User.query.filter_by(is_active=True).count()
    pending_flags = AbuseFlag.query.filter_by(is_reviewed=False).count()

    return jsonify({
        'total_incidents': total,
        'active_incidents': active,
        'resolved_incidents': resolved,
        'false_alarms': false_alarms,
        'total_users': total_users,
        'pending_abuse_flags': pending_flags,
        'blockchain_blocks': _get_chain_length(),
    }), 200


def _get_chain_length():
    """Safely get blockchain chain length."""
    try:
        from ..services.blockchain_service import BlockchainService
        return BlockchainService.get_chain_length()
    except Exception:
        return 0


def _validate_pagination(args) -> tuple:
    """Validate and extract pagination params. Returns (page, per_page, error_response)."""
    try:
        page = int(args.get('page', 1))
        per_page = int(args.get('per_page', 20))
        if page < 1:
            page = 1
        if per_page < 1:
            per_page = 20
        per_page = min(per_page, 100)
        return page, per_page, None
    except (ValueError, TypeError):
        return None, None, (jsonify({'error': 'Invalid pagination parameters'}), 400)


@dashboard_bp.route('/incidents', methods=['GET'])
@jwt_required()
@permission_required(['sos_view_own', 'sos_view_all'])
def list_incidents():
    """List incidents with filters and pagination. Non-admin users only see their own."""
    page, per_page, error = _validate_pagination(request.args)
    if error:
        return error

    user_id = get_jwt_identity()
    status = request.args.get('status')

    query = Incident.query.order_by(Incident.created_at.desc())

    has_view_all = PermissionsService.check_permission(user_id, Permission.SOS_VIEW_ALL)
    if not has_view_all:
        query = query.filter_by(user_id=str(user_id))

    if status:
        try:
            status_enum = IncidentStatus(status)
            query = query.filter_by(status=status_enum)
        except ValueError:
            return jsonify({'error': f'Invalid status: {status}'}), 400

    result = paginate_query(query, page, per_page)
    return jsonify(result), 200


@dashboard_bp.route('/incident/<incident_id>', methods=['GET'])
@jwt_required()
@permission_required(['sos_view_own', 'sos_view_all'])
def get_incident(incident_id):
    """Get detailed incident information (owner or user with sos_view_all permission)."""
    if not validate_uuid(incident_id):
        return jsonify({'error': 'Invalid incident ID format'}), 400

    incident = db.session.get(Incident, incident_id)
    if not incident:
        return jsonify({'error': 'Incident not found'}), 404

    user_id = get_jwt_identity()
    is_admin = PermissionsService.is_admin(user_id)
    is_owner = incident.user_id and incident.user_id == str(user_id)
    has_view_all = PermissionsService.check_permission(user_id, Permission.SOS_VIEW_ALL)

    if not is_admin and not is_owner and not has_view_all:
        logger.warning(f"Unauthorized incident access attempt: user={user_id} incident={incident_id}")
        return jsonify({'error': 'Access denied'}), 403

    data = incident.to_dict()
    data['evidence'] = [e.to_dict() for e in incident.evidence]
    data['alert_logs'] = [a.to_dict() for a in incident.alert_logs]
    if incident.user:
        data['user'] = incident.user.to_dict()

    return jsonify(data), 200


@dashboard_bp.route('/incident/<incident_id>/status', methods=['PUT'])
@permission_required('incident_update_all')
def update_incident_status(incident_id):
    """Update incident status (admin only)."""
    if not validate_uuid(incident_id):
        return jsonify({'error': 'Invalid incident ID format'}), 400

    incident = db.session.get(Incident, incident_id)
    if not incident:
        return jsonify({'error': 'Incident not found'}), 404

    data = request.get_json(silent=True) or {}
    new_status = data.get('status')
    if not new_status:
        return jsonify({'error': 'Status required'}), 400

    try:
        incident.status = IncidentStatus(new_status)
    except ValueError:
        return jsonify({'error': f'Invalid status: {new_status}'}), 400

    db.session.commit()
    logger.info(f"Incident {incident_id} status updated to {new_status}")
    return jsonify(incident.to_dict()), 200


@dashboard_bp.route('/abuse-flags', methods=['GET'])
@permission_required('admin_abuse')
def list_abuse_flags():
    """List abuse flags for human review (admin only)."""
    page, per_page, error = _validate_pagination(request.args)
    if error:
        return error

    reviewed = request.args.get('reviewed')

    query = AbuseFlag.query.order_by(AbuseFlag.last_seen.desc())
    if reviewed is not None:
        query = query.filter_by(is_reviewed=(reviewed.lower() == 'true'))

    result = paginate_query(query, page, per_page)
    return jsonify(result), 200


@dashboard_bp.route('/abuse-flags/<flag_id>/review', methods=['PUT'])
@permission_required('admin_abuse')
def review_abuse_flag(flag_id):
    """Mark abuse flag as reviewed (admin only)."""
    if not validate_uuid(flag_id):
        return jsonify({'error': 'Invalid flag ID format'}), 400

    flag = db.session.get(AbuseFlag, flag_id)
    if not flag:
        return jsonify({'error': 'Flag not found'}), 404

    data = request.get_json(silent=True) or {}
    from ..utils.validators import sanitize_input
    flag.is_reviewed = True
    flag.reviewer_notes = sanitize_input(data.get('notes', ''), max_length=1000)
    db.session.commit()
    return jsonify(flag.to_dict()), 200
