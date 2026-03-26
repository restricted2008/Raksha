import logging
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from ..extensions import limiter
from ..models import Evidence, Incident
from ..services.evidence_service import create_evidence_entry, verify_evidence_integrity
from ..utils.validators import validate_uuid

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

    if not validate_uuid(incident_id):
        return jsonify({'error': 'Invalid incident ID format'}), 400

    incident = Incident.query.get(incident_id)
    if not incident:
        return jsonify({'error': 'Incident not found'}), 404

    if incident.user_id and incident.user_id != user_id:
        return jsonify({'error': 'Unauthorized'}), 403

    file = request.files.get('file')
    if not file:
        return jsonify({'error': 'No file provided'}), 400

    # Validate file size (max 50MB)
    MAX_FILE_SIZE = 50 * 1024 * 1024
    file_data = file.read()
    if len(file_data) > MAX_FILE_SIZE:
        return jsonify({'error': 'File too large (max 50MB)'}), 413

    # Validate allowed MIME types
    ALLOWED_MIME_TYPES = {
        'audio/mpeg', 'audio/wav', 'audio/ogg', 'audio/aac', 'audio/mp4',
        'audio/webm', 'audio/x-m4a', 'image/jpeg', 'image/png',
        'application/octet-stream',
    }
    content_type = file.content_type or 'application/octet-stream'
    if content_type not in ALLOWED_MIME_TYPES:
        return jsonify({'error': f'File type not allowed: {content_type}'}), 400

    evidence_type = request.form.get('type', 'audio')

    try:
        # Sanitize filename to prevent path traversal
        import os
        import re as _re
        safe_filename = _re.sub(r'[^\w.\-]', '_', os.path.basename(file.filename or 'upload'))
        evidence = create_evidence_entry(
            incident_id=incident_id,
            file_data=file_data,
            filename=safe_filename,
            content_type=content_type,
            evidence_type=evidence_type,
        )
        return jsonify(evidence.to_dict()), 201
    except Exception as e:
        logger.error(f"Evidence upload error: {e}")
        return jsonify({'error': 'Failed to upload evidence'}), 500


@evidence_bp.route('/<incident_id>', methods=['GET'])
@jwt_required()
def get_evidence(incident_id):
    """Get all evidence for an incident (owner only)."""
    if not validate_uuid(incident_id):
        return jsonify({'error': 'Invalid incident ID format'}), 400

    incident = Incident.query.get(incident_id)
    if not incident:
        return jsonify({'error': 'Incident not found'}), 404

    # Verify the requesting user owns this incident
    user_id = get_jwt_identity()
    if incident.user_id and incident.user_id != str(user_id):
        return jsonify({'error': 'Access denied'}), 403

    evidence_list = Evidence.query.filter_by(incident_id=incident_id).all()
    return jsonify([e.to_dict() for e in evidence_list]), 200


@evidence_bp.route('/verify/<evidence_id>', methods=['GET'])
@jwt_required()
def verify_evidence(evidence_id):
    """Verify evidence integrity by checking SHA-256 hash."""
    if not validate_uuid(evidence_id):
        return jsonify({'error': 'Invalid evidence ID format'}), 400

    result = verify_evidence_integrity(evidence_id)
    if result is None:
        return jsonify({'error': 'Evidence not found'}), 404
    return jsonify(result), 200
