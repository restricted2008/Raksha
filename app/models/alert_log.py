import uuid
import enum
from datetime import datetime, timezone
from ..extensions import db


class AlertChannel(str, enum.Enum):
    SMS = 'sms'
    EMAIL = 'email'
    PUSH = 'push'


class AlertStatus(str, enum.Enum):
    SENT = 'sent'
    FAILED = 'failed'
    PENDING = 'pending'


class AlertLog(db.Model):
    """Log of all alerts dispatched for an incident."""
    __tablename__ = 'alert_logs'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    incident_id = db.Column(
        db.String(36), db.ForeignKey('incidents.id', ondelete='CASCADE'), nullable=False, index=True
    )
    contact_id = db.Column(db.String(36), nullable=True)
    channel = db.Column(
        db.Enum(AlertChannel, values_callable=lambda x: [e.value for e in x]),
        nullable=False
    )
    recipient_phone = db.Column(db.String(20), nullable=True)
    recipient_email = db.Column(db.String(255), nullable=True)
    message_content = db.Column(db.Text, nullable=True)
    status = db.Column(
        db.Enum(AlertStatus, values_callable=lambda x: [e.value for e in x]),
        default=AlertStatus.PENDING,
        nullable=False
    )
    provider = db.Column(db.String(50), nullable=True)
    sent_at = db.Column(db.DateTime, nullable=True)
    delivered_at = db.Column(db.DateTime, nullable=True)
    error_message = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    def to_dict(self):
        return {
            'id': self.id,
            'incident_id': self.incident_id,
            'contact_id': self.contact_id,
            'channel': self.channel.value if self.channel else None,
            'recipient_phone': self.recipient_phone,
            'recipient_email': self.recipient_email,
            'status': self.status.value if self.status else None,
            'provider': self.provider,
            'sent_at': self.sent_at.isoformat() if self.sent_at else None,
            'delivered_at': self.delivered_at.isoformat() if self.delivered_at else None,
            'error_message': self.error_message,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self):
        return f'<AlertLog {self.id} channel={self.channel} status={self.status}>'
