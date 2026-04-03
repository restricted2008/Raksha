import hashlib
import logging
from datetime import datetime, timezone

from ..extensions import db
from ..models import Incident, Evidence, AlertLog, EmergencyContact, User

logger = logging.getLogger(__name__)


def _verify_on_chain(ev: Evidence) -> str:
    """
    Verify evidence using blockchain record — no file download required.
    Returns: 'verified' | 'tampered' | 'not_on_chain' | 'check_failed'
    """
    try:
        from .blockchain_service import BlockchainService
        result = BlockchainService.verify_evidence(ev.id, ev.sha256_hash)
        if result.get('on_chain'):
            return 'verified' if result.get('verified') else 'tampered'
        return 'not_on_chain'
    except Exception as e:
        logger.warning(f"Blockchain check failed for evidence {ev.id}: {e}")
        return 'check_failed'


def _build_timeline(incident: Incident, alert_logs: list, evidence_list: list) -> list:
    """Build a chronological timeline of events for the FIR."""
    events = []

    if incident.timestamp:
        events.append({
            'time': incident.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC'),
            'description': f'SOS triggered via {incident.trigger_type.value if incident.trigger_type else "unknown"}'
                           + (f' from {incident.location_zone}' if incident.location_zone else ''),
        })

    for ev in sorted(evidence_list, key=lambda e: e.timestamp.isoformat() if e.timestamp else ''):
        if ev.timestamp:
            events.append({
                'time': ev.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC'),
                'description': f'Evidence uploaded — type: {ev.type.value if ev.type else "unknown"}'
                               f', size: {ev.file_size or 0} bytes',
            })

    for log in sorted(alert_logs, key=lambda l: (l.sent_at or l.created_at or datetime.min).isoformat() if (l.sent_at or l.created_at) else ''):
        sent_at = log.sent_at or log.created_at
        if sent_at:
            recipient = log.recipient_phone or log.recipient_email or 'contact'
            events.append({
                'time': sent_at.strftime('%Y-%m-%d %H:%M:%S UTC'),
                'description': f'Alert dispatched via {log.channel.value if log.channel else "unknown"}'
                               f' to {recipient} — status: {log.status.value if log.status else "unknown"}',
            })

    if incident.resolved_at:
        events.append({
            'time': incident.resolved_at.strftime('%Y-%m-%d %H:%M:%S UTC'),
            'description': f'Incident {incident.status.value if incident.status else "updated"}'
                           + (f' — {incident.resolution_notes}' if incident.resolution_notes else ''),
        })

    # Sort all events by time string (ISO format sorts correctly)
    events.sort(key=lambda e: e['time'])
    return events


def compile_fir_package(incident_id: str) -> dict | None:
    """
    Compile all data for an incident into a structured FIR package.
    Uses blockchain hash verification — no file re-download needed.
    """
    incident = db.session.get(Incident, incident_id)
    if not incident:
        logger.error(f"FIR compile: incident {incident_id} not found")
        return None

    # ── Evidence verification via blockchain (no download) ──
    evidence_list = Evidence.query.filter_by(incident_id=incident_id).all()
    verified_items = []
    tampered_items = []

    for ev in evidence_list:
        status = _verify_on_chain(ev)
        item = {**ev.to_dict(), 'integrity': status}
        if status == 'verified':
            verified_items.append(item)
        else:
            tampered_items.append(item)
            if status == 'tampered':
                logger.warning(f"Tampered evidence detected in FIR: {ev.id}")

    # ── Chain hash over all verified evidence ──
    chain_hash = None
    if verified_items:
        chain_input = ':'.join(sorted(e['sha256_hash'] for e in verified_items)).encode()
        chain_hash = hashlib.sha256(chain_input).hexdigest()

    # ── Blockchain chain verification ──
    blockchain_status = {'valid': None, 'length': 0}
    try:
        from .blockchain_service import BlockchainService
        blockchain_status = BlockchainService.verify_chain()
    except Exception as e:
        logger.warning(f"Blockchain chain verification failed: {e}")

    # ── User info ──
    user = db.session.get(User, incident.user_id) if incident.user_id else None

    # ── Emergency contacts ──
    contacts = []
    if incident.user_id:
        contacts = EmergencyContact.query.filter_by(user_id=incident.user_id).all()

    # ── Alert dispatch logs ──
    alert_logs = AlertLog.query.filter_by(incident_id=incident_id).all()

    # ── Timeline ──
    timeline = _build_timeline(incident, alert_logs, evidence_list)

    # ── FIR number ──
    date_part = (incident.created_at or datetime.now(timezone.utc)).strftime('%Y%m%d')
    fir_number = f"RAKSHA/{date_part}/{incident_id[:8].upper()}"

    return {
        'fir_number': fir_number,
        'incident': incident.to_dict(include_evidence=False),
        'user': user.to_dict() if user else None,
        'emergency_contacts': [c.to_dict() for c in contacts],
        'evidence_count': len(evidence_list),
        'verified_evidence': verified_items,
        'tampered_evidence': tampered_items,
        'alert_logs': [a.to_dict() for a in alert_logs],
        'alerts_sent': sum(1 for a in alert_logs if a.status and a.status.value == 'sent'),
        'timeline': timeline,
        'chain_hash': chain_hash,
        'blockchain': {
            'valid': blockchain_status.get('valid'),
            'length': blockchain_status.get('length', 0),
            'latest_block': blockchain_status.get('latest_block'),
        },
        'compiled_at': datetime.now(timezone.utc).isoformat(),
        'court_admissible': len(tampered_items) == 0 and len(verified_items) > 0,
    }
