"""
FIR (First Information Report) API endpoint.
Compiles evidence into a court-admissible package with blockchain verification.
"""
import logging
from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required
from ..extensions import limiter
from ..services.fir_service import compile_fir_package

logger = logging.getLogger(__name__)

fir_bp = Blueprint('fir', __name__)


@fir_bp.route('/compile/<incident_id>', methods=['POST'])
@jwt_required()
@limiter.limit("10/minute")
def compile_fir(incident_id):
    """Compile FIR package with blockchain-verified evidence."""
    package = compile_fir_package(incident_id)
    if not package:
        return jsonify({'error': 'Incident not found'}), 404

    return jsonify(package), 200


@fir_bp.route('/verify/<incident_id>', methods=['GET'])
@jwt_required()
def verify_fir_evidence(incident_id):
    """Verify all evidence for an incident against blockchain."""
    from ..services.blockchain_service import BlockchainService
    from ..models import Evidence

    evidence_list = Evidence.query.filter_by(incident_id=incident_id).all()
    if not evidence_list:
        return jsonify({'error': 'No evidence found'}), 404

    results = []
    for ev in evidence_list:
        result = BlockchainService.verify_evidence(ev.id, ev.sha256_hash)
        results.append(result)

    all_verified = all(r.get('verified', False) for r in results)
    return jsonify({
        'incident_id': incident_id,
        'total_evidence': len(results),
        'all_verified': all_verified,
        'court_admissible': all_verified and len(results) > 0,
        'evidence_verification': results,
    }), 200
