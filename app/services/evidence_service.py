import hashlib
import logging
from datetime import datetime, timezone
from ..extensions import db
from ..models import Evidence, EvidenceType
from .storage_service import upload_file, download_file

logger = logging.getLogger(__name__)


def compute_sha256(data: bytes) -> str:
    """Compute SHA-256 hash of bytes. Returns hex digest."""
    return hashlib.sha256(data).hexdigest()


def create_evidence_entry(
    incident_id: str,
    file_data: bytes,
    filename: str,
    content_type: str,
    evidence_type: str = 'audio',
) -> Evidence:
    """
    Hash file BEFORE upload, store hash in DB for tamper detection.
    """
    sha256 = compute_sha256(file_data)

    try:
        ev_type = EvidenceType(evidence_type)
    except ValueError:
        ev_type = EvidenceType.AUDIO

    # Upload to Azure Blob Storage (or local fallback)
    file_url = upload_file(
        data=file_data,
        filename=f"{incident_id}/{sha256[:8]}_{filename}",
        content_type=content_type,
    )

    evidence = Evidence(
        incident_id=incident_id,
        type=ev_type,
        file_url=file_url,
        sha256_hash=sha256,
        file_size=len(file_data),
        mime_type=content_type,
        timestamp=datetime.now(timezone.utc),
    )
    db.session.add(evidence)
    db.session.commit()
    logger.info(f"Evidence created: {evidence.id} hash={sha256[:16]}...")

    # Auto-add to blockchain — use Celery task (async) if available, sync fallback
    try:
        from .celery_tasks import process_evidence_blockchain
        process_evidence_blockchain.delay(evidence.id, sha256, incident_id)
        logger.info(f"Evidence {evidence.id} queued for blockchain chaining (async)")
    except Exception:
        # Celery unavailable — chain synchronously (dev / no-worker mode)
        try:
            from .blockchain_service import BlockchainService
            block = BlockchainService.add_evidence_block(
                evidence_id=evidence.id,
                evidence_hash=sha256,
                incident_id=incident_id,
            )
            logger.info(f"Evidence {evidence.id} chained to block #{block.block_index} (sync)")
        except Exception as e:
            logger.error(f"Blockchain chaining failed for evidence {evidence.id}: {e}")

    return evidence


def verify_evidence_integrity(evidence_id: str) -> dict | None:
    """
    Verify evidence integrity by re-downloading and re-hashing.
    Returns dict with verification result.
    """
    evidence = db.session.get(Evidence, evidence_id)
    if not evidence:
        return None

    if not evidence.file_url:
        return {
            'evidence_id': evidence_id,
            'stored_hash': evidence.sha256_hash,
            'computed_hash': None,
            'is_intact': False,
            'reason': 'No file URL stored',
        }

    try:
        file_data = download_file(evidence.file_url)
        computed = compute_sha256(file_data)
        is_intact = computed == evidence.sha256_hash
        return {
            'evidence_id': evidence_id,
            'stored_hash': evidence.sha256_hash,
            'computed_hash': computed,
            'is_intact': is_intact,
        }
    except Exception as e:
        logger.error(f"Evidence integrity check failed for {evidence_id}: {e}")
        return {
            'evidence_id': evidence_id,
            'stored_hash': evidence.sha256_hash,
            'computed_hash': None,
            'is_intact': False,
            'reason': str(e),
        }
