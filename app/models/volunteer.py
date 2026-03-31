"""
RAKSHA Volunteer Model.
Volunteers are verified users who respond to nearby SOS alerts.
Includes VolunteerResponse lifecycle tracking.
"""
import uuid
import enum
from datetime import datetime, timezone
from ..extensions import db


class VolunteerStatus(str, enum.Enum):
    PENDING = 'pending'
    ACTIVE = 'active'
    INACTIVE = 'inactive'
    SUSPENDED = 'suspended'


class Volunteer(db.Model):
    """Verified responder who can react to nearby SOS alerts."""
    __tablename__ = 'volunteers'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = db.Column(db.String(36), db.ForeignKey('users.id', ondelete='CASCADE'),
                        nullable=False, unique=True, index=True)

    # Identity
    name = db.Column(db.String(255), nullable=False)
    phone = db.Column(db.String(20), nullable=False, index=True)
    email = db.Column(db.String(255), nullable=True)

    # Verification
    status = db.Column(
        db.Enum(VolunteerStatus, values_callable=lambda x: [e.value for e in x]),
        default=VolunteerStatus.PENDING,
        nullable=False,
        index=True,
    )
    verified = db.Column(db.Boolean, default=False, nullable=False)
    verified_at = db.Column(db.DateTime, nullable=True)
    verified_by = db.Column(db.String(36), nullable=True)   # Admin user ID

    # Profile
    organization = db.Column(db.String(255), nullable=True)
    badge_number = db.Column(db.String(50), nullable=True)
    skills = db.Column(db.JSON, nullable=True)  # ['first_aid', 'self_defense', 'counseling']

    # Real-time location
    latitude = db.Column(db.Float, nullable=True, index=True)
    longitude = db.Column(db.Float, nullable=True, index=True)
    last_location_update = db.Column(db.DateTime, nullable=True)

    # Availability
    is_active = db.Column(db.Boolean, default=True, nullable=False, index=True)
    is_available = db.Column(db.Boolean, default=True, nullable=False)
    radius_km = db.Column(db.Float, default=5.0, nullable=False)   # Max response distance

    # Push notifications
    fcm_token = db.Column(db.String(512), nullable=True)

    # Stats
    total_responses = db.Column(db.Integer, default=0, nullable=False)
    successful_responses = db.Column(db.Integer, default=0, nullable=False)
    average_response_time_seconds = db.Column(db.Float, nullable=True)
    rating = db.Column(db.Float, nullable=True)   # 1–5 stars

    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    user = db.relationship('User', backref=db.backref('volunteer_profile', uselist=False))
    responses = db.relationship('VolunteerResponse', backref='volunteer', lazy='dynamic',
                                cascade='all, delete-orphan')

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'name': self.name,
            'phone': self.phone[-4:].rjust(len(self.phone), '*') if self.phone else None,
            'status': self.status.value if self.status else None,
            'verified': self.verified,
            'organization': self.organization,
            'skills': self.skills,
            'is_available': self.is_available,
            'radius_km': self.radius_km,
            'total_responses': self.total_responses,
            'successful_responses': self.successful_responses,
            'rating': self.rating,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }

    def update_location(self, latitude: float, longitude: float):
        self.latitude = latitude
        self.longitude = longitude
        self.last_location_update = datetime.now(timezone.utc)

    @staticmethod
    def find_nearby(latitude: float, longitude: float, radius_km: float = 10.0, limit: int = 20):
        """
        Find active volunteers within radius using Haversine approximation.
        Bounding-box pre-filter then exact distance check.
        """
        import math
        if latitude is None or longitude is None:
            return []

        lat_delta = radius_km / 111.0
        lon_delta = radius_km / (111.0 * max(math.cos(math.radians(latitude)), 0.01))

        candidates = Volunteer.query.filter(
            Volunteer.status == VolunteerStatus.ACTIVE,
            Volunteer.is_active.is_(True),
            Volunteer.latitude.isnot(None),
            Volunteer.longitude.isnot(None),
            Volunteer.latitude.between(latitude - lat_delta, latitude + lat_delta),
            Volunteer.longitude.between(longitude - lon_delta, longitude + lon_delta),
        ).all()

        results = []
        for v in candidates:
            dist = _haversine(latitude, longitude, v.latitude, v.longitude)
            if dist <= radius_km:
                results.append((v, dist))

        results.sort(key=lambda x: x[1])
        return results[:limit]

    def __repr__(self):
        return f'<Volunteer {self.name} status={self.status}>'


class VolunteerResponse(db.Model):
    """Tracks a volunteer's response lifecycle for a specific incident."""
    __tablename__ = 'volunteer_responses'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    volunteer_id = db.Column(db.String(36), db.ForeignKey('volunteers.id', ondelete='CASCADE'),
                             nullable=False, index=True)
    incident_id = db.Column(db.String(36), db.ForeignKey('incidents.id', ondelete='CASCADE'),
                            nullable=False, index=True)

    # Timeline
    notified_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    accepted_at = db.Column(db.DateTime, nullable=True)
    arrived_at = db.Column(db.DateTime, nullable=True)
    completed_at = db.Column(db.DateTime, nullable=True)

    # Status: notified → accepted → arrived → completed | declined
    status = db.Column(db.String(20), default='notified', nullable=False)
    decline_reason = db.Column(db.String(255), nullable=True)

    distance_km = db.Column(db.Float, nullable=True)

    # Feedback
    user_rating = db.Column(db.Integer, nullable=True)    # 1–5
    user_feedback = db.Column(db.Text, nullable=True)
    volunteer_notes = db.Column(db.Text, nullable=True)

    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    incident = db.relationship('Incident', backref='volunteer_responses', lazy='joined')

    def to_dict(self):
        return {
            'id': self.id,
            'volunteer_id': self.volunteer_id,
            'incident_id': self.incident_id,
            'status': self.status,
            'notified_at': self.notified_at.isoformat() if self.notified_at else None,
            'accepted_at': self.accepted_at.isoformat() if self.accepted_at else None,
            'arrived_at': self.arrived_at.isoformat() if self.arrived_at else None,
            'distance_km': self.distance_km,
            'user_rating': self.user_rating,
        }

    def __repr__(self):
        return f'<VolunteerResponse {self.id} status={self.status}>'


def _haversine(lat1, lon1, lat2, lon2):
    """Distance in km between two lat/lon points (Haversine formula)."""
    import math
    R = 6371
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2) ** 2
         + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2))
         * math.sin(dlon / 2) ** 2)
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
