import pytest
from unittest.mock import patch


def test_check_velocity_no_flag(app, db):
    """No velocity flag when count is under threshold."""
    with app.app_context():
        from app.services.abuse_detection_service import check_velocity
        # With empty DB there are 0 incidents - below threshold of 5
        result = check_velocity('9111111111')
        assert result is False


def test_check_velocity_creates_flag(app, db):
    """Velocity flag created when count exceeds threshold."""
    from app.models import Incident, TriggerType, IncidentStatus
    from app.extensions import db as _db

    with app.app_context():
        # Create 6 incidents for same phone to exceed threshold
        for _ in range(6):
            inc = Incident(
                source_phone='9222222222',
                trigger_type=TriggerType.MISSED_CALL,
                status=IncidentStatus.ACTIVE,
            )
            _db.session.add(inc)
        _db.session.commit()

        from app.services.abuse_detection_service import check_velocity
        result = check_velocity('9222222222')
        assert result is True
