import logging
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from ..extensions import db, limiter
from ..models import Evidence, Incident
from ..services.evidence_service import create_evidence_entry, verify_evidence_integrity

logger = logging.getLogger(__name__)

evidence_bp = Blueprint('evidence', __name__)


@evidence_bp.route('/upload', methods=['POST'])
@jwt_required()
@limiter.limit("30/minute")
def upload_evidence():
    """Upload audio evidence chunk with SHA-256 hash before upload."""
    user_id = get_jwt_identity()

    incident_id = request.form.get('incident_id') or (request.get_json(silent=True) or {}).get('incident_id')
    if not incident_id:
        return jsonify({'error': 'incident_id required'}), 400

    incident = Incident.query.get(incident_id)
    if not incident:
        return jsonify({'error': 'Incident not found'}), 404

    if incident.user_id and incident.user_id != user_id:
        return jsonify({'error': 'Unauthorized'}), 403

    file = request.files.get('file')
    if not file:
        return jsonify({'error': 'No file provided'}), 400

    file_data = file.read()
    evidence_type = request.form.get('type', 'audio')

    try:
        evidence = create_evidence_entry(
            incident_id=incident_id,
            file_data=file_data,
            filename=file.filename,
            content_type=file.content_type or 'application/octet-stream',
            evidence_type=evidence_type,
        )
        return jsonify(evidence.to_dict()), 201
    except Exception as e:
        logger.error(f"Evidence upload error: {e}")
        return jsonify({'error': 'Failed to upload evidence'}), 500


@evidence_bp.route('/<incident_id>', methods=['GET'])
@jwt_required()
def get_evidence(incident_id):
    """Get all evidence for an incident."""
    incident = Incident.query.get(incident_id)
    if not incident:
        return jsonify({'error': 'Incident not found'}), 404

    evidence_list = Evidence.query.filter_by(incident_id=incident_id).all()
    return jsonify([e.to_dict() for e in evidence_list]), 200


@evidence_bp.route('/verify/<evidence_id>', methods=['GET'])
@jwt_required()
def verify_evidence(evidence_id):
    """Verify evidence integrity by checking SHA-256 hash."""
    result = verify_evidence_integrity(evidence_id)
    if result is None:
        return jsonify({'error': 'Evidence not found'}), 404
    return jsonify(result), 200
