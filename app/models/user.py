import uuid
from datetime import datetime, timezone
from ..extensions import db


class User(db.Model):
    """User model - represents a registered RAKSHA user."""
    __tablename__ = 'users'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = db.Column(db.String(255), nullable=False)
    phone = db.Column(db.String(20), unique=True, nullable=False, index=True)
    email = db.Column(db.String(255), nullable=True)
    aadhaar_hash = db.Column(db.String(64), nullable=True)   # SHA-256 only, never plaintext

    is_verified = db.Column(db.Boolean, default=False, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    is_admin = db.Column(db.Boolean, default=False, nullable=False)

    # Push notifications (FCM)
    fcm_token = db.Column(db.String(512), nullable=True)
    fcm_platform = db.Column(db.String(20), nullable=True)   # 'android' | 'ios' | 'web'

    # Last known location (for volunteer matching and app-SOS)
    last_known_latitude = db.Column(db.Float, nullable=True)
    last_known_longitude = db.Column(db.Float, nullable=True)
    last_location_update = db.Column(db.DateTime, nullable=True)

    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    contacts = db.relationship('EmergencyContact', backref='user', lazy='dynamic',
                               cascade='all, delete-orphan')
    incidents = db.relationship('Incident', backref='user', lazy='dynamic',
                                cascade='all, delete-orphan')

    def to_dict(self):
        """Serialize user — never exposes aadhaar_hash."""
        return {
            'id': self.id,
            'name': self.name,
            'phone': self.phone,
            'email': self.email,
            'is_verified': self.is_verified,
            'is_active': self.is_active,
            'has_fcm_token': bool(self.fcm_token),
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self):
        return f'<User {self.phone}>'
