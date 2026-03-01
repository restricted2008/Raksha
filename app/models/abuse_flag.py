import uuid
import enum
from datetime import datetime, timezone
from ..extensions import db


class FlagType(str, enum.Enum):
    VELOCITY = 'velocity'
    PATTERN = 'pattern'
    MULTI_LOCATION = 'multi_location'


class AbuseFlag(db.Model):
    """Abuse detection flag - goes to human review queue, NEVER auto-disabled."""
    __tablename__ = 'abuse_flags'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    phone = db.Column(db.String(20), nullable=False, index=True)
    flag_type = db.Column(
        db.Enum(FlagType, values_callable=lambda x: [e.value for e in x]),
        nullable=False
    )
    count = db.Column(db.Integer, default=1, nullable=False)
    first_seen = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    last_seen = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    is_reviewed = db.Column(db.Boolean, default=False, nullable=False)
    reviewer_notes = db.Column(db.Text, nullable=True)
    auto_flagged = db.Column(db.Boolean, default=True, nullable=False)

    def to_dict(self):
        return {
            'id': self.id,
            'phone': self.phone,
            'flag_type': self.flag_type.value if self.flag_type else None,
            'count': self.count,
            'first_seen': self.first_seen.isoformat() if self.first_seen else None,
            'last_seen': self.last_seen.isoformat() if self.last_seen else None,
            'is_reviewed': self.is_reviewed,
            'reviewer_notes': self.reviewer_notes,
            'auto_flagged': self.auto_flagged,
        }

    def __repr__(self):
        return f'<AbuseFlag {self.phone} type={self.flag_type}>'
