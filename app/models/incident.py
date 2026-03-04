import uuid
import enum
from datetime import datetime, timezone
from ..extensions import db


class IncidentStatus(str, enum.Enum):
    ACTIVE = 'active'
    RESOLVED = 'resolved'
    REVIEWING = 'reviewing'
    FALSE_ALARM = 'false_alarm'


class TriggerType(str, enum.Enum):
    MISSED_CALL = 'missed_call'
    APP = 'app'
    MANUAL = 'manual'


class Incident(db.Model):
    """SOS incident record."""
    __tablename__ = 'incidents'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = db.Column(db.String(36), db.ForeignKey('users.id', ondelete='SET NULL'), nullable=True, index=True)
    timestamp = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    cell_tower_id = db.Column(db.String(100), nullable=True)
    location_zone = db.Column(db.String(255), nullable=True)
    latitude = db.Column(db.Float, nullable=True)
    longitude = db.Column(db.Float, nullable=True)
    status = db.Column(
        db.Enum(IncidentStatus, values_callable=lambda x: [e.value for e in x]),
        default=IncidentStatus.ACTIVE,
        nullable=False,
        index=True
    )
    trigger_type = db.Column(
        db.Enum(TriggerType, values_callable=lambda x: [e.value for e in x]),
        default=TriggerType.MISSED_CALL,
        nullable=False
    )
    source_phone = db.Column(db.String(20), nullable=True, index=True)
    is_test = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    evidence = db.relationship('Evidence', backref='incident', lazy='dynamic', cascade='all, delete-orphan')
    alert_logs = db.relationship('AlertLog', backref='incident', lazy='dynamic', cascade='all, delete-orphan')

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'timestamp': self.timestamp.isoformat() if self.timestamp else None,
            'cell_tower_id': self.cell_tower_id,
            'location_zone': self.location_zone,
            'latitude': self.latitude,
            'longitude': self.longitude,
            'status': self.status.value if self.status else None,
            'trigger_type': self.trigger_type.value if self.trigger_type else None,
            'source_phone': (self.source_phone[-4:].rjust(len(self.source_phone), '*')) if self.source_phone else None,
            'is_test': self.is_test,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self):
        return f'<Incident {self.id} status={self.status}>'
