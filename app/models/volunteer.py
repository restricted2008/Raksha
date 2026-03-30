import uuid
import enum
from datetime import datetime, timezone
from ..extensions import db


class VolunteerStatus(str, enum.Enum):
    ACTIVE = 'active'
    INACTIVE = 'inactive'
    SUSPENDED = 'suspended'


class Volunteer(db.Model):
    """Nearby volunteer who can respond to SOS alerts."""
    __tablename__ = 'volunteers'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = db.Column(db.String(36), db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    name = db.Column(db.String(255), nullable=False)
    phone = db.Column(db.String(20), nullable=False, index=True)
    email = db.Column(db.String(255), nullable=True)

    # Geo-location for proximity queries
    latitude = db.Column(db.Float, nullable=True, index=True)
    longitude = db.Column(db.Float, nullable=True, index=True)
    last_location_update = db.Column(db.DateTime, nullable=True)

    # FCM token for push notifications
    fcm_token = db.Column(db.String(512), nullable=True)

    status = db.Column(
        db.Enum(VolunteerStatus, values_callable=lambda x: [e.value for e in x]),
        default=VolunteerStatus.ACTIVE,
        nullable=False,
        index=True,
    )
    radius_km = db.Column(db.Float, default=5.0, nullable=False)  # Willing response radius
    verified = db.Column(db.Boolean, default=False, nullable=False)
    total_responses = db.Column(db.Integer, default=0, nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    user = db.relationship('User', backref=db.backref('volunteer_profile', uselist=False))

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'name': self.name,
            'phone': self.phone[-4:].rjust(len(self.phone), '*') if self.phone else None,
            'latitude': self.latitude,
            'longitude': self.longitude,
            'status': self.status.value if self.status else None,
            'radius_km': self.radius_km,
            'verified': self.verified,
            'total_responses': self.total_responses,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }

    @staticmethod
    def find_nearby(latitude: float, longitude: float, radius_km: float = 10.0, limit: int = 20):
        """
        Find active volunteers within radius using Haversine approximation.
        For SQLite dev: uses bounding-box filter + Python-side distance calc.
        For PostgreSQL prod: can use PostGIS or earthdistance extension.
        """
        import math

        if latitude is None or longitude is None:
            return []

        # Bounding box approximation (1 degree lat ~ 111km)
        lat_delta = radius_km / 111.0
        lon_delta = radius_km / (111.0 * max(math.cos(math.radians(latitude)), 0.01))

        candidates = Volunteer.query.filter(
            Volunteer.status == VolunteerStatus.ACTIVE,
            Volunteer.latitude.isnot(None),
            Volunteer.longitude.isnot(None),
            Volunteer.latitude.between(latitude - lat_delta, latitude + lat_delta),
            Volunteer.longitude.between(longitude - lon_delta, longitude + lon_delta),
        ).all()

        # Refine with Haversine distance
        results = []
        for v in candidates:
            dist = _haversine(latitude, longitude, v.latitude, v.longitude)
            if dist <= radius_km:
                results.append((v, dist))

        results.sort(key=lambda x: x[1])
        return results[:limit]

    def __repr__(self):
        return f'<Volunteer {self.name} status={self.status}>'


def _haversine(lat1, lon1, lat2, lon2):
    """Calculate distance in km between two lat/lon points."""
    import math
    R = 6371  # Earth radius in km
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2) ** 2
         + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2))
         * math.sin(dlon / 2) ** 2)
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
