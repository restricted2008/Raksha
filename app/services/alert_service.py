import logging
from datetime import datetime, timezone
from ..extensions import db
from ..models import Incident, EmergencyContact, AlertLog, AlertChannel, AlertStatus, User
from .sms_service import send_sms
from .email_service import send_contact_alert_email, send_ngo_alert_email
from ..utils.helpers import format_sos_sms
from flask import current_app

logger = logging.getLogger(__name__)


def dispatch_alerts(incident_id: str) -> int:
    """
    Dispatch all alerts for an incident (SMS + email).
    Designed to complete within 5 seconds.
    Returns number of alerts sent.
    """
    incident = Incident.query.get(incident_id)
    if not incident:
        logger.error(f"dispatch_alerts: incident {incident_id} not found")
        return 0

    sent_count = 0
    incident_dict = incident.to_dict()

    # Alert emergency contacts
    if incident.user_id:
        user = User.query.get(incident.user_id)
        contacts = EmergencyContact.query.filter_by(user_id=incident.user_id).all()
        user_name = user.name if user else 'Unknown'

        for contact in contacts:
            sms_text = format_sos_sms(user_name, incident.location_zone or 'Unknown Area')
            _send_sms_alert(incident_id, contact, sms_text)
            sent_count += 1

            if contact.email:
                _send_email_alert(incident_id, contact, incident_dict)
                sent_count += 1
    else:
        # Unregistered user - alert NGO partners
        _alert_ngos(incident_id, incident_dict)
        sent_count += 1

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
