"""
Alert dispatch orchestration service.
Dispatches SOS alerts via ALL channels: SMS, Email, Push, Volunteer network.
Designed to complete critical path (SMS) within 5 seconds.
"""
import logging
from datetime import datetime, timezone
from ..extensions import db
from ..models import Incident, EmergencyContact, AlertLog, AlertChannel, AlertStatus, User
from ..models.volunteer import Volunteer
from .sms_service import send_sms
from .email_service import send_contact_alert_email, send_ngo_alert_email
from .notification_service import (
    send_sos_alert_to_volunteers,
    send_push_notification,
)
from ..utils.helpers import format_sos_sms
from flask import current_app

logger = logging.getLogger(__name__)


def dispatch_alerts(incident_id: str) -> int:
    """
    Dispatch all alerts for an incident (SMS + email + push + volunteers).
    Returns number of alerts sent.

    Alert priority order:
    1. SMS to emergency contacts (critical - works on basic phones)
    2. Push notifications to contacts
    3. Push notifications to nearby volunteers
    4. Email to contacts
    5. Email to NGO network
    """
    incident = db.session.get(Incident, incident_id)
    if not incident:
        logger.error(f"dispatch_alerts: incident {incident_id} not found")
        return 0

    sent_count = 0
    incident_dict = incident.to_dict()

    if incident.user_id:
        user = db.session.get(User, incident.user_id)
        contacts = EmergencyContact.query.filter_by(user_id=incident.user_id).all()
        user_name = user.name if user else 'Unknown'

        # 1. SMS alerts (highest priority - reaches basic phones)
        for contact in contacts:
            sms_text = format_sos_sms(user_name, incident.location_zone or 'Unknown Area')
            _send_sms_alert(incident_id, contact, sms_text)
            sent_count += 1

        # 2. Push notifications to emergency contacts
        push_results = _send_push_alerts_to_contacts(incident_id, incident_dict, contacts)
        sent_count += len(push_results)

        # 3. Push notifications to nearby volunteers
        volunteer_count = _alert_nearby_volunteers(incident_id, incident_dict, incident)
        sent_count += volunteer_count

        # 4. Email alerts to contacts
        for contact in contacts:
            if contact.email:
                _send_email_alert(incident_id, contact, incident_dict)
                sent_count += 1
    else:
        # Unregistered user - alert NGO partners
        _alert_ngos(incident_id, incident_dict)
        sent_count += 1

    # === POLICE PORTAL INTEGRATION ===
    # Auto-assign nearest police station for response coordination
    _assign_police_station(incident_id, incident)
    
    # Trigger blockchain evidence generation for police access
    _trigger_evidence_generation(incident_id)

    logger.info(f"Dispatched {sent_count} alerts for incident {incident_id}")
    return sent_count


def _send_sms_alert(incident_id: str, contact: EmergencyContact, message: str):
    """Send SMS alert and log result."""
    log = AlertLog(
        incident_id=incident_id,
        contact_id=contact.id,
        channel=AlertChannel.SMS,
        recipient_phone=contact.phone,
        message_content=message,
        status=AlertStatus.PENDING,
    )
    db.session.add(log)
    db.session.flush()

    result = send_sms(contact.phone, message)
    log.status = AlertStatus.SENT if result['success'] else AlertStatus.FAILED
    log.provider = result.get('provider', '')
    log.sent_at = datetime.now(timezone.utc)
    if not result['success']:
        log.error_message = result.get('error', '')
    db.session.commit()


def _send_push_alerts_to_contacts(incident_id: str, incident_dict: dict, contacts: list) -> list:
    """Send push notifications to emergency contacts and log results."""
    results = []

    for contact in contacts:
        # Contacts don't have FCM tokens directly - they're non-app users.
        # Push notifications go to the USER's app (if they have it).
        # Skip contacts without FCM tokens.
        fcm_token = getattr(contact, 'fcm_token', None)
        if not fcm_token:
            continue

        log = AlertLog(
            incident_id=incident_id,
            contact_id=contact.id,
            channel=AlertChannel.PUSH,
            recipient_phone=contact.phone,
            status=AlertStatus.PENDING,
        )
        db.session.add(log)
        db.session.flush()

        result = send_push_notification(
            fcm_token=fcm_token,
            title="RAKSHA SOS ALERT",
            body=f"Emergency SOS from {incident_dict.get('location_zone', 'Unknown')}",
            data={
                'type': 'sos_alert',
                'incident_id': incident_id,
                'latitude': str(incident_dict.get('latitude', '')),
                'longitude': str(incident_dict.get('longitude', '')),
            },
        )

        log.status = AlertStatus.SENT if result.get('success') else AlertStatus.FAILED
        log.provider = result.get('provider', 'firebase')
        log.sent_at = datetime.now(timezone.utc)
        if not result.get('success'):
            log.error_message = result.get('error', '')
        db.session.commit()
        results.append(result)

    return results


def _alert_nearby_volunteers(incident_id: str, incident_dict: dict, incident: Incident) -> int:
    """Find and alert nearby volunteers via push notification."""
    if not incident.latitude or not incident.longitude:
        logger.info(f"No location for incident {incident_id} - skipping volunteer alerts")
        return 0

    try:
        nearby = Volunteer.find_nearby(
            latitude=incident.latitude,
            longitude=incident.longitude,
            radius_km=10.0,
            limit=20,
        )

        if not nearby:
            logger.info(f"No nearby volunteers for incident {incident_id}")
            return 0

        results = send_sos_alert_to_volunteers(incident_dict, nearby)

        # Log each volunteer alert
        for result in results:
            log = AlertLog(
                incident_id=incident_id,
                channel=AlertChannel.PUSH,
                status=AlertStatus.SENT if result.get('success') else AlertStatus.FAILED,
                provider='firebase_volunteer',
                sent_at=datetime.now(timezone.utc),
                error_message=result.get('error', '') if not result.get('success') else None,
            )
            db.session.add(log)

        db.session.commit()
        logger.info(f"Alerted {len(results)} nearby volunteers for incident {incident_id}")
        return len(results)

    except Exception as e:
        logger.error(f"Volunteer alert failed for incident {incident_id}: {e}")
        return 0


def _send_email_alert(incident_id: str, contact: EmergencyContact, incident_dict: dict):
    """Send email alert and log result."""
    log = AlertLog(
        incident_id=incident_id,
        contact_id=contact.id,
        channel=AlertChannel.EMAIL,
        recipient_email=contact.email,
        status=AlertStatus.PENDING,
    )
    db.session.add(log)
    db.session.flush()

    success = send_contact_alert_email(contact.email, contact.name, incident_dict)
    log.status = AlertStatus.SENT if success else AlertStatus.FAILED
    log.provider = 'smtp'
    log.sent_at = datetime.now(timezone.utc)
    db.session.commit()


def _alert_ngos(incident_id: str, incident_dict: dict):
    """Alert configured NGO email addresses."""
    ngo_emails = current_app.config.get('NGO_ALERT_EMAILS', [])
    for email in ngo_emails:
        email = email.strip()
        if not email:
            continue
        log = AlertLog(
            incident_id=incident_id,
            channel=AlertChannel.EMAIL,
            recipient_email=email,
            status=AlertStatus.PENDING,
        )
        db.session.add(log)
        db.session.flush()

        success = send_ngo_alert_email(email, incident_dict)
        log.status = AlertStatus.SENT if success else AlertStatus.FAILED
        log.provider = 'smtp'
        log.sent_at = datetime.now(timezone.utc)
        db.session.commit()


def _assign_police_station(incident_id: str, incident: Incident) -> None:
    """
    Auto-assign nearest police station to incident.
    Non-critical: failures here do NOT block core SOS alert dispatch.
    """
    if not incident.latitude or not incident.longitude:
        logger.debug(f"No coordinates for incident {incident_id} - skipping station assignment")
        return
    
    try:
        from .police_station_service import assign_nearest_station_to_incident
        result = assign_nearest_station_to_incident(incident_id)
        if result.get('success'):
            logger.info(
                f"Police station auto-assigned for incident {incident_id}: "
                f"{result.get('assigned_station', {}).get('name', 'Unknown')}"
            )
        else:
            logger.warning(f"Police station assignment failed for {incident_id}: {result.get('error')}")
    except Exception as e:
        # Non-critical: log and continue
        logger.warning(f"Police station assignment error for {incident_id}: {e}")


def _trigger_evidence_generation(incident_id: str) -> None:
    """
    Trigger initial blockchain evidence registration for the incident.
    Creates a baseline evidence record that police can access via the portal.
    Non-critical: failures here do NOT block core SOS alert dispatch.
    """
    try:
        from .blockchain_service import BlockchainService
        from ..models import Evidence, EvidenceType
        
        # Check if any evidence already exists
        existing = Evidence.query.filter_by(incident_id=incident_id).first()
        if existing:
            logger.debug(f"Evidence already exists for incident {incident_id}")
            return
        
        # Create initial incident record evidence (metadata only)
        incident = db.session.get(Incident, incident_id)
        if not incident:
            return
        
        # Build incident metadata as initial evidence
        metadata = {
            'incident_id': incident_id,
            'trigger_type': incident.trigger_type.value if incident.trigger_type else 'unknown',
            'source_phone_hash': hash(incident.source_phone or ''),  # Hash for privacy
            'latitude': incident.latitude,
            'longitude': incident.longitude,
            'location_zone': incident.location_zone,
            'timestamp': datetime.now(timezone.utc).isoformat(),
        }
        
        # Register on blockchain for tamper-proof record
        import json
        import hashlib
        metadata_json = json.dumps(metadata, sort_keys=True)
        sha256_hash = hashlib.sha256(metadata_json.encode()).hexdigest()
        
        block = BlockchainService.add_evidence(
            evidence_id=f"incident-meta-{incident_id}",
            sha256_hash=sha256_hash,
        )
        
        if block:
            logger.info(f"Initial blockchain evidence registered for incident {incident_id}")
        
    except Exception as e:
        # Non-critical: log and continue - core SOS dispatch must complete
        logger.warning(f"Evidence generation trigger error for {incident_id}: {e}")
