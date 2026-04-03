"""
Blockchain Evidence API endpoints.
Compiles evidence into a court-admissible package with blockchain verification.

SECURITY: These endpoints are restricted to Government Portal and Police Portal users only.
Regular users cannot access evidence compilation - they must request it via government channels.

Renamed from FIR (First Information Report) to Blockchain Evidence for clarity.
"""
import logging
from functools import wraps
from datetime import datetime, timezone
from flask import Blueprint, jsonify, render_template, g, request
from flask_jwt_extended import jwt_required, get_jwt_identity, verify_jwt_in_request, get_jwt
from ..extensions import db, limiter
from ..models import Incident
from ..models.gov_user import GovUser, GovDepartment
from ..services.fir_service import compile_fir_package
from ..utils.validators import validate_uuid

logger = logging.getLogger(__name__)

# Renamed from fir_bp for clarity; URL prefix remains backward-compatible
blockchain_evidence_bp = Blueprint('blockchain_evidence', __name__)

# Backward compatibility alias
fir_bp = blockchain_evidence_bp


def gov_or_police_required(fn):
    """
    Decorator to restrict access to Government Portal AND Police Portal users.
    Blockchain evidence is accessible to both government officials and police officers.
    """
    @wraps(fn)
    def wrapper(*args, **kwargs):
        verify_jwt_in_request()
        claims = get_jwt()
        
        # Must be a government user (includes police)
        if claims.get('user_type') != 'gov':
            logger.warning(f"Non-government user attempted blockchain evidence access")
            return jsonify({
                'success': False,
                'error': 'Government or Police authentication required',
                'message': 'Blockchain evidence is restricted to authorized officials'
            }), 403
        
        user_id = get_jwt_identity()
        gov_user = db.session.get(GovUser, user_id)
        
        if not gov_user:
            return jsonify({'success': False, 'error': 'User not found'}), 404
        
        if not gov_user.is_active:
            return jsonify({'success': False, 'error': 'Account is deactivated'}), 403
        
        if not gov_user.is_verified:
            return jsonify({'success': False, 'error': 'Account pending verification'}), 403
        
        # Allow: admins, users with evidence permission, or police department
        has_access = (
            gov_user.is_admin or
            gov_user.can_view_evidence or
            gov_user.department == GovDepartment.POLICE
        )
        
        if not has_access:
            return jsonify({
                'success': False,
                'error': 'Insufficient permissions to access blockchain evidence'
            }), 403
        
        g.gov_user = gov_user
        return fn(*args, **kwargs)
    return wrapper


# Keep old decorator name for backward compatibility
gov_portal_required = gov_or_police_required


def _check_incident_jurisdiction(incident_id: str, gov_user: GovUser) -> tuple:
    """
    Check if government user has jurisdiction over incident.
    Returns (incident, error_response).
    """
    if not validate_uuid(incident_id):
        return None, (jsonify({'success': False, 'error': 'Invalid incident ID format'}), 400)

    incident = db.session.get(Incident, incident_id)
    if not incident:
        return None, (jsonify({'success': False, 'error': 'Incident not found'}), 404)

    # Admins have access to all incidents
    if gov_user.is_admin:
        return incident, None
    
    # Check jurisdiction (district-based)
    if incident.location_zone and gov_user.district:
        if gov_user.district not in incident.location_zone:
            logger.warning(
                f"Jurisdiction violation: gov_user={gov_user.id} district={gov_user.district} "
                f"incident={incident_id} zone={incident.location_zone}"
            )
            return None, (jsonify({
                'success': False,
                'error': 'Incident not in your jurisdiction'
            }), 403)

    return incident, None


@blockchain_evidence_bp.route('/compile/<incident_id>', methods=['POST'])
@gov_portal_required
@limiter.limit("10/minute")
def compile_blockchain_evidence(incident_id):
    """
    Compile blockchain evidence package for an incident.
    
    Returns court-admissible evidence package with:
    - All verified evidence items with blockchain hashes
    - Tamper-detection status for each item
    - Complete incident timeline
    - Blockchain chain hash for package integrity
    
    RESTRICTED: Government Portal users only.
    """
    incident, error = _check_incident_jurisdiction(incident_id, g.gov_user)
    if error:
        return error

    package = compile_fir_package(incident_id)
    if not package:
        logger.error(f"Failed to compile blockchain evidence for incident {incident_id}")
        return jsonify({'success': False, 'error': 'Failed to compile evidence package'}), 500

    # Log access for audit trail
    logger.info(
        f"Blockchain evidence compiled: incident={incident_id} "
        f"gov_user={g.gov_user.employee_id} department={g.gov_user.department.value}"
    )

    return jsonify({
        'success': True,
        'blockchain_evidence': package
    }), 200


@blockchain_evidence_bp.route('/document/<incident_id>', methods=['GET'])
@gov_portal_required
@limiter.limit("10/minute")
def blockchain_evidence_document(incident_id):
    """
    Render blockchain evidence as a printable HTML document.
    For official record-keeping and court submission.
    
    RESTRICTED: Government Portal users only.
    """
    # Check download permission
    if not g.gov_user.can_download_reports and not g.gov_user.is_admin:
        return jsonify({
            'success': False,
            'error': 'Insufficient permissions to download evidence documents'
        }), 403
    
    incident, error = _check_incident_jurisdiction(incident_id, g.gov_user)
    if error:
        return error

    package = compile_fir_package(incident_id)
    if not package:
        return jsonify({'success': False, 'error': 'Failed to compile evidence package'}), 500

    inc = package['incident']

    # Build the context the template expects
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

    # Build evidence list for template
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

    logger.info(
        f"Blockchain evidence document rendered: incident={incident_id} "
        f"gov_user={g.gov_user.employee_id}"
    )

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


@blockchain_evidence_bp.route('/verify/<incident_id>', methods=['GET'])
@gov_portal_required
def verify_blockchain_evidence(incident_id):
    """
    Verify all evidence for an incident against blockchain.
    Returns detailed verification status for each evidence item.
    
    RESTRICTED: Government Portal users only.
    """
    incident, error = _check_incident_jurisdiction(incident_id, g.gov_user)
    if error:
        return error

    from ..services.blockchain_service import BlockchainService
    from ..models import Evidence

    evidence_list = Evidence.query.filter_by(incident_id=incident_id).all()
    if not evidence_list:
        return jsonify({'success': False, 'error': 'No evidence found for incident'}), 404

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
    
    logger.info(
        f"Blockchain evidence verification: incident={incident_id} "
        f"total={len(results)} verified={sum(1 for r in results if r['verified'])} "
        f"gov_user={g.gov_user.employee_id}"
    )
    
    return jsonify({
        'success': True,
        'incident_id': incident_id,
        'total_evidence': len(results),
        'all_verified': all_verified,
        'court_admissible': all_verified and len(results) > 0,
        'evidence_verification': results,
    }), 200
