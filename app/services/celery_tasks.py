"""
Celery async task definitions for background processing.
These tasks handle time-sensitive SOS dispatch without blocking the webhook response.
"""
import logging
from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=5)
def dispatch_alerts_async(self, incident_id: str, phone: str):
    """
    Async task: dispatch all SOS alerts (SMS, email, push, volunteer).
    Retries up to 3 times on failure with 5s delay.
    """
    try:
        from app import create_app
        app = create_app()
        with app.app_context():
            from app.services.alert_service import dispatch_alerts
            from app.services.abuse_detection_service import check_velocity, check_daily_volume

            sent = dispatch_alerts(incident_id)
            logger.info(f"[Celery] Dispatched {sent} alerts for incident {incident_id}")

            # Run abuse detection checks
            check_velocity(phone)
            check_daily_volume(phone)
    except Exception as exc:
        logger.error(f"[Celery] Alert dispatch failed for {incident_id}: {exc}")
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=2, default_retry_delay=10)
def process_evidence_blockchain(self, evidence_id: str, evidence_hash: str, incident_id: str):
    """
    Async task: add evidence to blockchain (PoW mining can be slow).
    """
    try:
        from app import create_app
        app = create_app()
        with app.app_context():
            from app.services.blockchain_service import BlockchainService

            block = BlockchainService.add_evidence_block(
                evidence_id=evidence_id,
                evidence_hash=evidence_hash,
                incident_id=incident_id,
            )
            logger.info(f"[Celery] Evidence {evidence_id} chained to block #{block.block_index}")
    except Exception as exc:
        logger.error(f"[Celery] Blockchain chaining failed for {evidence_id}: {exc}")
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=2, default_retry_delay=30)
def anchor_block_ethereum(self, block_hash: str):
    """
    Async task: anchor block to Ethereum Sepolia testnet.
    """
    try:
        from app import create_app
        app = create_app()
        with app.app_context():
            from app.services.blockchain_service import BlockchainService

            result = BlockchainService.anchor_to_ethereum(block_hash)
            if result.get('anchored'):
                logger.info(f"[Celery] Block anchored to Ethereum: tx={result['tx_hash']}")
            else:
                logger.warning(f"[Celery] Ethereum anchoring skipped: {result.get('reason')}")
    except Exception as exc:
        logger.error(f"[Celery] Ethereum anchoring failed: {exc}")
        raise self.retry(exc=exc)


@shared_task
def send_push_notification_async(fcm_token: str, title: str, body: str, data: dict = None):
    """Async task: send a single push notification."""
    try:
        from app import create_app
        app = create_app()
        with app.app_context():
            from app.services.notification_service import send_push_notification

            result = send_push_notification(fcm_token, title, body, data or {})
            if not result['success']:
                logger.warning(f"[Celery] Push notification failed: {result.get('error')}")
    except Exception as e:
        logger.error(f"[Celery] Push notification error: {e}")


@shared_task(bind=True, max_retries=2, default_retry_delay=10)
def notify_nearby_volunteers(self, incident_id: str, radius_km: float = 5.0):
    """
    Async task: notify volunteers near the incident via FCM push.
    Uses Volunteer.find_nearby() Haversine bounding-box query.
    Best-effort — does not retry on failure.
    """
    try:
        from app import create_app
        app = create_app()
        with app.app_context():
            from app.models import Incident
            from app.models.volunteer import Volunteer
            from app.services.notification_service import send_sos_alert_to_volunteers

            from app.extensions import db
            incident = db.session.get(Incident, incident_id)
            if not incident or not incident.latitude or not incident.longitude:
                logger.info(f"[Celery] Volunteer notify skipped {incident_id}: no location")
                return {'notified': 0}

            nearby = Volunteer.find_nearby(
                incident.latitude, incident.longitude, radius_km=radius_km, limit=20
            )
            if not nearby:
                logger.info(
                    f"[Celery] No volunteers within {radius_km}km of incident {incident_id}"
                )
                return {'notified': 0}

            incident_dict = incident.to_dict()
            results = send_sos_alert_to_volunteers(incident_dict, nearby)
            logger.info(
                f"[Celery] Notified {len(results)} volunteers for incident {incident_id}"
            )
            return {'notified': len(results)}
    except Exception as exc:
        logger.error(f"[Celery] Volunteer notification failed for {incident_id}: {exc}")
        return {'error': str(exc)}


@shared_task
def cleanup_expired_otps():
    """Periodic task: clean up expired OTPs from Redis (Redis TTL handles most, this is backup)."""
    logger.info("[Celery] OTP cleanup task executed (Redis TTL handles expiry)")


@shared_task
def verify_blockchain_integrity():
    """Periodic task: verify blockchain integrity and alert on tampering."""
    try:
        from app import create_app
        app = create_app()
        with app.app_context():
            from app.services.blockchain_service import BlockchainService

            result = BlockchainService.verify_chain()
            if not result['valid']:
                logger.critical(
                    f"[ALERT] Blockchain integrity check FAILED! "
                    f"Errors: {result['errors']}"
                )
            else:
                logger.info(
                    f"[Celery] Blockchain integrity verified: {result['length']} blocks OK"
                )
    except Exception as e:
        logger.error(f"[Celery] Blockchain verification error: {e}")
