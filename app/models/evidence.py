import uuid
import enum
from datetime import datetime, timezone
from ..extensions import db


class EvidenceType(str, enum.Enum):
    AUDIO = 'audio'
    LOCATION = 'location'
    METADATA = 'metadata'
    SCREENSHOT = 'screenshot'


class Evidence(db.Model):
    """Evidence record for an SOS incident."""
    __tablename__ = 'evidence'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    incident_id = db.Column(
        db.String(36), db.ForeignKey('incidents.id', ondelete='CASCADE'), nullable=False, index=True
    )
    type = db.Column(
        db.Enum(EvidenceType, values_callable=lambda x: [e.value for e in x]),
        nullable=False
    )
    file_url = db.Column(db.String(1024), nullable=True)
    sha256_hash = db.Column(db.String(64), nullable=False)  # Tamper-proof hash
    file_size = db.Column(db.BigInteger, nullable=True)
    mime_type = db.Column(db.String(100), nullable=True)
    encryption_iv = db.Column(db.String(64), nullable=True)
    timestamp = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    def to_dict(self):
        return {
            'id': self.id,
            'incident_id': self.incident_id,
            'type': self.type.value if self.type else None,
            'file_url': self.file_url,
            'sha256_hash': self.sha256_hash,
            'file_size': self.file_size,
            'mime_type': self.mime_type,
            'timestamp': self.timestamp.isoformat() if self.timestamp else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self):
        return f'<Evidence {self.id} type={self.type}>'
