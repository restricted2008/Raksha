import uuid
import enum
from datetime import datetime, timezone
from ..extensions import db


class OrganizationType(str, enum.Enum):
    NGO = 'ngo'
    JOURNALIST = 'journalist'
    LAWYER = 'lawyer'
    ACTIVIST = 'activist'


class NgoPartner(db.Model):
    """NGO / partner organization record."""
    __tablename__ = 'ngo_partners'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = db.Column(db.String(255), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    phone = db.Column(db.String(20), nullable=True)
    region = db.Column(db.String(255), nullable=True)
    is_verified = db.Column(db.Boolean, default=False, nullable=False)
    organization_type = db.Column(
        db.Enum(OrganizationType, values_callable=lambda x: [e.value for e in x]),
        default=OrganizationType.NGO,
        nullable=False
    )
    alert_preferences = db.Column(db.JSON, nullable=True, default=dict)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'email': self.email,
            'phone': self.phone,
            'region': self.region,
            'is_verified': self.is_verified,
            'organization_type': self.organization_type.value if self.organization_type else None,
            'alert_preferences': self.alert_preferences,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self):
        return f'<NgoPartner {self.name}>'
