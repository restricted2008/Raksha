import logging
from flask import current_app, render_template
from flask_mail import Message
from ..extensions import mail
from ..utils.retry import retry_with_backoff, CircuitBreakerOpenError

logger = logging.getLogger(__name__)


def send_alert_email(to_email: str, subject: str, template: str, **kwargs) -> bool:
    """Send HTML email alert using Flask-Mail and Jinja2 template."""
    try:
        return _send_email_with_retry(to_email, subject, template, **kwargs)
    except CircuitBreakerOpenError:
        logger.error(f"SMTP circuit breaker open - email to {to_email} deferred")
        return False
    except Exception as e:
        logger.error(f"Email send failed to {to_email}: {e}")
        return False


@retry_with_backoff(
    max_retries=2,
    base_delay=0.5,
    max_delay=5.0,
    exceptions=(Exception,),
    circuit_breaker_name='smtp',
)
def _send_email_with_retry(to_email: str, subject: str, template: str, **kwargs) -> bool:
    """Send email with retry + circuit breaker protection."""
    html_body = render_template(template, **kwargs)
    msg = Message(
        subject=subject,
        recipients=[to_email],
        html=html_body,
        sender=current_app.config.get('MAIL_DEFAULT_SENDER', 'raksha@example.com'),
    )
    mail.send(msg)
    logger.info(f"Email sent to {to_email}: {subject}")
    return True


def send_ngo_alert_email(to_email: str, incident: dict) -> bool:
    """Send SOS alert email to NGO partner."""
    return send_alert_email(
        to_email=to_email,
        subject=f"[RAKSHA SOS ALERT] Incident {incident.get('id', '')[:8]}",
        template='emails/ngo_alert.html',
        incident=incident,
    )


def send_contact_alert_email(to_email: str, contact_name: str, incident: dict) -> bool:
    """Send SOS alert email to emergency contact."""
    return send_alert_email(
        to_email=to_email,
        subject="[RAKSHA] Emergency SOS Alert",
        template='emails/contact_alert.html',
        contact_name=contact_name,
        incident=incident,
    )
