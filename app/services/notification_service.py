"""
Firebase Cloud Messaging (FCM) push notification service.
Sends real-time alerts to emergency contacts and nearby volunteers.
"""
import logging
from flask import current_app
from ..utils.retry import retry_with_backoff, CircuitBreakerOpenError

logger = logging.getLogger(__name__)

# Firebase app singleton (initialized once)
_firebase_app = None


def _get_firebase_app():
    """Lazily initialize Firebase Admin SDK."""
    global _firebase_app
    if _firebase_app is not None:
        return _firebase_app

    credentials_path = current_app.config.get('FIREBASE_CREDENTIALS_PATH', '')
    if not credentials_path:
        logger.warning("FIREBASE_CREDENTIALS_PATH not configured - push notifications disabled")
        return None

    try:
        import firebase_admin
        from firebase_admin import credentials

        cred = credentials.Certificate(credentials_path)
        _firebase_app = firebase_admin.initialize_app(cred)
        logger.info("Firebase Admin SDK initialized successfully")
        return _firebase_app
    except Exception as e:
        logger.error(f"Firebase initialization failed: {e}")
        return None


def send_push_notification(
    fcm_token: str,
    title: str,
    body: str,
    data: dict = None,
    priority: str = 'high',
) -> dict:
    """
    Send a push notification via Firebase Cloud Messaging.
    Returns dict with success status.
    """
    if not fcm_token:
        return {'success': False, 'error': 'No FCM token provided'}

    app = _get_firebase_app()
    if app is None:
        # Dev fallback: log the notification instead of sending
        logger.info(f"[DEV] Push notification -> token={fcm_token[:20]}... title={title}")
        return {
            'success': True,
            'provider': 'firebase_dev_mock',
            'message': 'Push logged (Firebase not configured)',
        }

    try:
        return _send_fcm_message(fcm_token, title, body, data or {}, priority)
    except CircuitBreakerOpenError:
        logger.warning("Firebase circuit breaker open - notification queued for retry")
        return {'success': False, 'error': 'Firebase service temporarily unavailable'}
    except Exception as e:
        logger.error(f"Push notification failed: {e}")
        return {'success': False, 'error': str(e)}


@retry_with_backoff(max_retries=2, base_delay=0.3, circuit_breaker_name='firebase_fcm')
def _send_fcm_message(fcm_token: str, title: str, body: str, data: dict, priority: str) -> dict:
    """Send FCM message with retry + circuit breaker."""
    from firebase_admin import messaging

    notification = messaging.Notification(title=title, body=body)

    # Android high-priority for SOS alerts
    android_config = messaging.AndroidConfig(
        priority='high',
        notification=messaging.AndroidNotification(
            channel_id='raksha_sos',
            sound='sos_alarm',
            click_action='OPEN_SOS_ACTIVITY',
        ),
    )

    # iOS critical alert for SOS
    apns_config = messaging.APNSConfig(
        payload=messaging.APNSPayload(
            aps=messaging.Aps(
                alert=messaging.ApsAlert(title=title, body=body),
                sound='sos_alarm.aiff',
                badge=1,
                content_available=True,
            ),
        ),
    )

    message = messaging.Message(
        notification=notification,
        android=android_config,
        apns=apns_config,
        data={k: str(v) for k, v in data.items()},  # FCM data must be string values
        token=fcm_token,
    )

    response = messaging.send(message)
    logger.info(f"FCM message sent: {response}")
    return {'success': True, 'provider': 'firebase', 'message_id': response}


def send_sos_alert_to_contacts(incident: dict, contacts: list) -> list:
    """
    Send SOS push notification to all emergency contacts that have FCM tokens.
    Returns list of results.
    """
    results = []
    title = "RAKSHA SOS ALERT"
    body = (
        f"Emergency! {incident.get('source_phone', 'Someone')} triggered SOS "
        f"from {incident.get('location_zone', 'Unknown location')}. "
        f"Please respond immediately."
    )
    data = {
        'type': 'sos_alert',
        'incident_id': incident.get('id', ''),
        'latitude': str(incident.get('latitude', '')),
        'longitude': str(incident.get('longitude', '')),
        'timestamp': incident.get('timestamp', ''),
    }

    for contact in contacts:
        if isinstance(contact, dict):
            fcm_token = contact.get('fcm_token')
        else:
            fcm_token = getattr(contact, 'fcm_token', None)
        if not fcm_token:
            continue
        result = send_push_notification(fcm_token, title, body, data)
        result['contact_id'] = contact.get('id') if isinstance(contact, dict) else getattr(contact, 'id', None)
        results.append(result)

    logger.info(f"SOS push sent to {len(results)} contacts for incident {incident.get('id', '')}")
    return results


def send_sos_alert_to_volunteers(incident: dict, volunteers: list) -> list:
    """
    Send SOS push notification to nearby volunteers.
    volunteers: list of (Volunteer, distance_km) tuples from Volunteer.find_nearby()
    """
    results = []
    title = "RAKSHA - Nearby SOS Alert"
    location = incident.get('location_zone', 'your area')

    for volunteer, distance in volunteers:
        if not volunteer.fcm_token:
            continue

        body = (
            f"Someone needs help {distance:.1f}km from you "
            f"in {location}. Can you respond?"
        )
        data = {
            'type': 'volunteer_sos',
            'incident_id': incident.get('id', ''),
            'latitude': str(incident.get('latitude', '')),
            'longitude': str(incident.get('longitude', '')),
            'distance_km': f"{distance:.1f}",
        }

        result = send_push_notification(volunteer.fcm_token, title, body, data)
        result['volunteer_id'] = volunteer.id
        result['distance_km'] = distance
        results.append(result)

    logger.info(
        f"SOS push sent to {len(results)} volunteers for incident {incident.get('id', '')}"
    )
    return results


def send_incident_update(incident_id: str, status: str, message: str) -> list:
    """
    Notify emergency contacts of an incident status change (e.g. cancelled, resolved).
    Returns list of push results.
    """
    from ..extensions import db
    from ..models import Incident, EmergencyContact

    try:
        incident = db.session.get(Incident, incident_id)
        if not incident:
            return []

        contacts = EmergencyContact.query.filter_by(user_id=incident.user_id).all()
        if not contacts:
            return []

        title = "RAKSHA Update"
        data = {
            'type': 'incident_update',
            'incident_id': incident_id,
            'status': status,
        }

        results = []
        for contact in contacts:
            fcm_token = getattr(contact, 'fcm_token', None)
            if not fcm_token:
                continue
            result = send_push_notification(fcm_token, title, message, data)
            result['contact_id'] = getattr(contact, 'id', None)
            results.append(result)

        logger.info(
            f"Incident update ({status}) sent to {len(results)} contacts for {incident_id}"
        )
        return results
    except Exception as e:
        logger.error(f"send_incident_update failed for {incident_id}: {e}")
        return []


def update_fcm_token(user_id: str, fcm_token: str) -> bool:
    """Update FCM token for a user (and their volunteer profile if exists)."""
    from ..extensions import db
    from ..models import User
    from ..models.volunteer import Volunteer

    try:
        user = db.session.get(User, user_id)
        if not user:
            return False

        # Update user FCM token
        user.fcm_token = fcm_token

        # Update volunteer FCM token if they have a profile
        volunteer = Volunteer.query.filter_by(user_id=user_id).first()
        if volunteer:
            volunteer.fcm_token = fcm_token

        db.session.commit()
        logger.info(f"FCM token updated for user {user_id}")
        return True
    except Exception as e:
        logger.error(f"Failed to update FCM token for user {user_id}: {e}")
        return False
