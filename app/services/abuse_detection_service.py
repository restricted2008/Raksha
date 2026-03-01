import logging
from datetime import datetime, timezone, timedelta
from ..extensions import db
from ..models import AbuseFlag, FlagType, Incident

logger = logging.getLogger(__name__)

# Thresholds
VELOCITY_THRESHOLD = 5       # > 5 SOS in 10 minutes
DAILY_VOLUME_THRESHOLD = 40  # > 40 SOS in 24 hours
MULTI_LOCATION_THRESHOLD = 3  # > 3 distinct zones in 1 hour


def _get_or_create_flag(phone: str, flag_type: FlagType) -> AbuseFlag:
    flag = AbuseFlag.query.filter_by(phone=phone, flag_type=flag_type).first()
    if flag:
        flag.count += 1
        flag.last_seen = datetime.now(timezone.utc)
    else:
        flag = AbuseFlag(phone=phone, flag_type=flag_type)
        db.session.add(flag)
    db.session.commit()
    return flag


def check_velocity(phone: str) -> bool:
    """
    Flag if >5 SOS from same phone in 10 minutes.
    NEVER auto-disables - goes to human review queue only.
    """
    window = datetime.now(timezone.utc) - timedelta(minutes=10)
    count = Incident.query.filter(
        Incident.source_phone == phone,
        Incident.created_at >= window,
    ).count()

    if count > VELOCITY_THRESHOLD:
        flag = _get_or_create_flag(phone, FlagType.VELOCITY)
        logger.warning(f"Velocity abuse flag for {phone}: {count} SOS in 10 min (flag #{flag.id})")
        return True
    return False


def check_daily_volume(phone: str) -> bool:
    """
    Flag if >40 SOS from same phone in 24 hours.
    NEVER auto-disables - goes to human review queue only.
    """
    window = datetime.now(timezone.utc) - timedelta(hours=24)
    count = Incident.query.filter(
        Incident.source_phone == phone,
        Incident.created_at >= window,
    ).count()

    if count > DAILY_VOLUME_THRESHOLD:
        flag = _get_or_create_flag(phone, FlagType.PATTERN)
        logger.warning(f"Daily volume abuse flag for {phone}: {count} SOS in 24h (flag #{flag.id})")
        return True
    return False


def check_multi_location(phone: str) -> bool:
    """
    Flag if >3 distinct location zones in 1 hour (impossible for single person).
    NEVER auto-disables - goes to human review queue only.
    """
    window = datetime.now(timezone.utc) - timedelta(hours=1)
    incidents = Incident.query.filter(
        Incident.source_phone == phone,
        Incident.created_at >= window,
        Incident.location_zone.isnot(None),
    ).all()

    distinct_zones = set(i.location_zone for i in incidents if i.location_zone)
    if len(distinct_zones) > MULTI_LOCATION_THRESHOLD:
        flag = _get_or_create_flag(phone, FlagType.MULTI_LOCATION)
        logger.warning(f"Multi-location abuse flag for {phone}: {distinct_zones} (flag #{flag.id})")
        return True
    return False
