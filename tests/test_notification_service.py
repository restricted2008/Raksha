"""Tests for Firebase notification service."""
import pytest
from unittest.mock import patch, MagicMock
from app.services.notification_service import (
    send_push_notification,
    send_sos_alert_to_contacts,
    send_sos_alert_to_volunteers,
    update_fcm_token,
)


class TestPushNotification:
    """Test push notification service."""

    def test_no_fcm_token_returns_failure(self, app):
        with app.app_context():
            result = send_push_notification('', 'Test', 'Body')
            assert result['success'] is False
            assert 'No FCM token' in result['error']

    def test_dev_mock_when_firebase_not_configured(self, app):
        """Without FIREBASE_CREDENTIALS_PATH, should log and return success."""
        with app.app_context():
            result = send_push_notification('fake-token-123', 'Test Alert', 'Test body')
            assert result['success'] is True
            assert result['provider'] == 'firebase_dev_mock'

    def test_send_sos_alert_to_contacts_empty(self, app):
        with app.app_context():
            incident = {'id': 'test-123', 'location_zone': 'Mumbai', 'source_phone': '****3210'}
            results = send_sos_alert_to_contacts(incident, [])
            assert results == []

    def test_send_sos_alert_to_volunteers_empty(self, app):
        with app.app_context():
            incident = {'id': 'test-123', 'location_zone': 'Mumbai'}
            results = send_sos_alert_to_volunteers(incident, [])
            assert results == []

    def test_send_sos_to_volunteers_with_token(self, app, db, sample_user):
        from app.models.volunteer import Volunteer
        with app.app_context():
            v = Volunteer(
                user_id=sample_user.id,
                name='Helper',
                phone='9876543211',
                latitude=19.12,
                longitude=72.87,
                fcm_token='test-token-456',
            )
            db.session.add(v)
            db.session.commit()

            incident = {
                'id': 'inc-123',
                'location_zone': 'Andheri, Mumbai',
                'latitude': 19.11,
                'longitude': 72.87,
            }
            results = send_sos_alert_to_volunteers(incident, [(v, 1.2)])
            assert len(results) == 1
            assert results[0]['success'] is True
            assert results[0]['volunteer_id'] == v.id


class TestFcmTokenUpdate:
    """Test FCM token update."""

    def test_update_fcm_token_no_user(self, app, db):
        with app.app_context():
            result = update_fcm_token('nonexistent-id', 'new-token')
            assert result is False

    def test_update_fcm_token_with_volunteer(self, app, db, sample_user):
        from app.models.volunteer import Volunteer
        with app.app_context():
            v = Volunteer(
                user_id=sample_user.id,
                name='Vol',
                phone='9876543210',
                fcm_token='old-token',
            )
            db.session.add(v)
            db.session.commit()

            result = update_fcm_token(sample_user.id, 'new-token')
            assert result is True
            db.session.refresh(v)
            assert v.fcm_token == 'new-token'
