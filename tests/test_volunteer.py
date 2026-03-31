"""Tests for Volunteer model and geo-query."""
from app.models.volunteer import Volunteer, VolunteerStatus, _haversine


class TestVolunteerModel:
    """Test Volunteer model."""

    def test_create_volunteer(self, app, db, sample_user):
        with app.app_context():
            v = Volunteer(
                user_id=sample_user.id,
                name='Test Volunteer',
                phone='9876543211',
                latitude=19.1136,
                longitude=72.8697,
                fcm_token='test-fcm-token-123',
            )
            db.session.add(v)
            db.session.commit()
            db.session.refresh(v)

            assert v.id is not None
            assert v.status == VolunteerStatus.PENDING
            assert v.radius_km == 5.0
            assert v.total_responses == 0
            assert v.verified is False

    def test_volunteer_to_dict_masks_phone(self, app, db, sample_user):
        with app.app_context():
            v = Volunteer(
                user_id=sample_user.id,
                name='Test Vol',
                phone='9876543211',
            )
            db.session.add(v)
            db.session.commit()
            d = v.to_dict()
            assert d['phone'] == '******3211'
            assert d['status'] == 'pending'

    def test_find_nearby_returns_sorted_by_distance(self, app, db):
        with app.app_context():
            from app.models import User
            # Create two separate users (volunteer.user_id is unique)
            u1 = User(name='Vol Near', phone='9000000001', is_verified=True)
            u2 = User(name='Vol Far', phone='9000000002', is_verified=True)
            db.session.add_all([u1, u2])
            db.session.flush()

            # Create volunteers at different distances from Andheri (19.1136, 72.8697)
            v1 = Volunteer(
                user_id=u1.id, name='Near', phone='9000000001',
                latitude=19.12, longitude=72.87, fcm_token='tok1',
                status=VolunteerStatus.ACTIVE,
            )
            v2 = Volunteer(
                user_id=u2.id, name='Far', phone='9000000002',
                latitude=19.20, longitude=72.90, fcm_token='tok2',
                status=VolunteerStatus.ACTIVE,
            )
            db.session.add_all([v1, v2])
            db.session.commit()

            results = Volunteer.find_nearby(19.1136, 72.8697, radius_km=20)
            assert len(results) == 2
            # Closer volunteer should be first
            assert results[0][0].name == 'Near'
            assert results[0][1] < results[1][1]  # distance comparison

    def test_find_nearby_excludes_inactive(self, app, db, sample_user):
        with app.app_context():
            v = Volunteer(
                user_id=sample_user.id, name='Inactive', phone='9876543211',
                latitude=19.12, longitude=72.87,
                status=VolunteerStatus.INACTIVE,
            )
            db.session.add(v)
            db.session.commit()

            results = Volunteer.find_nearby(19.1136, 72.8697, radius_km=20)
            assert len(results) == 0

    def test_find_nearby_no_location(self, app, db):
        with app.app_context():
            results = Volunteer.find_nearby(None, None)
            assert results == []

    def test_find_nearby_excludes_out_of_range(self, app, db, sample_user):
        with app.app_context():
            v = Volunteer(
                user_id=sample_user.id, name='TooFar', phone='9876543211',
                latitude=28.6315, longitude=77.2167,  # Delhi (far from Mumbai)
                status=VolunteerStatus.ACTIVE,
            )
            db.session.add(v)
            db.session.commit()

            results = Volunteer.find_nearby(19.1136, 72.8697, radius_km=10)
            assert len(results) == 0


class TestHaversine:
    """Test Haversine distance calculation."""

    def test_same_point(self):
        assert _haversine(19.1136, 72.8697, 19.1136, 72.8697) == 0.0

    def test_known_distance(self):
        # Mumbai to Delhi ~ 1150-1200 km
        dist = _haversine(19.0760, 72.8777, 28.7041, 77.1025)
        assert 1050 < dist < 1250

    def test_short_distance(self):
        # ~1 km apart
        dist = _haversine(19.1136, 72.8697, 19.1226, 72.8697)
        assert 0.5 < dist < 1.5
