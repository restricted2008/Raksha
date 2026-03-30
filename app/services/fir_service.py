import logging
from datetime import datetime, timezone
from ..extensions import db
from ..models import Incident, Evidence
from .evidence_service import compute_sha256, verify_evidence_integrity

logger = logging.getLogger(__name__)


def compile_fir_package(incident_id: str) -> dict | None:
    """
    Compile all evidence for an incident into a structured FIR package.
    Verifies SHA-256 hash chain for court admissibility.
    """
    incident = db.session.get(Incident, incident_id)
    if not incident:
        logger.error(f"FIR compile: incident {incident_id} not found")
        return None

    evidence_list = Evidence.query.filter_by(incident_id=incident_id).all()
    verified_items = []
    tampered_items = []

    for ev in evidence_list:
        integrity = verify_evidence_integrity(ev.id)
        if integrity and integrity.get('is_intact'):
            verified_items.append({**ev.to_dict(), 'integrity': 'verified'})
        else:
            reason = integrity.get('reason', 'hash_mismatch') if integrity else 'check_failed'
            tampered_items.append({**ev.to_dict(), 'integrity': reason})
            logger.warning(f"Tampered evidence detected: {ev.id}")

    # Build overall hash of all verified evidence hashes for chain integrity
    chain_input = ''.join(sorted(e['sha256_hash'] for e in verified_items)).encode()
    chain_hash = compute_sha256(chain_input) if verified_items else None

    return {
        'incident': incident.to_dict(),
        'evidence_count': len(evidence_list),
        'verified_evidence': verified_items,
        'tampered_evidence': tampered_items,
        'chain_hash': chain_hash,
        'compiled_at': datetime.now(timezone.utc).isoformat(),
        'court_admissible': len(tampered_items) == 0 and len(verified_items) > 0,
    }
