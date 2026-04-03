"""Tests for SOS idempotency and the new /trigger endpoint."""
from app.models import Incident, IncidentStatus


class TestSOSIdempotency:
    """Test SOS trigger idempotency and deduplication."""

    def test_sos_trigger_creates_incident(self, app, client, db, sample_user, auth_token):
        """POST /api/sos/trigger should create a new incident."""
        with app.app_context():
            resp = client.post(
                '/api/sos/trigger',
                json={'latitude': 19.1136, 'longitude': 72.8697},
                headers={'Authorization': f'Bearer {auth_token}'},
            )
            assert resp.status_code == 200
            data = resp.get_json()
            assert data['status'] == 'ok'
            assert 'incident_id' in data

            # Verify incident was created
            incident = db.session.get(Incident, data['incident_id'])
            assert incident is not None
            assert incident.status == IncidentStatus.ACTIVE
            assert incident.user_id == sample_user.id

    def test_sos_trigger_requires_auth(self, app, client):
        """POST /api/sos/trigger without JWT should return 401."""
        with app.app_context():
            resp = client.post('/api/sos/trigger', json={})
            assert resp.status_code == 401

    def test_duplicate_sos_returns_200(self, app, client, db, sample_user, auth_token):
        """Second SOS within 60s from same user should return duplicate status."""
        with app.app_context():
            # Clean any stale incidents from previous tests
            Incident.query.filter_by(source_phone=sample_user.phone).delete()
            db.session.commit()

            # First trigger
            resp1 = client.post(
                '/api/sos/trigger',
                json={'latitude': 19.1136, 'longitude': 72.8697},
                headers={'Authorization': f'Bearer {auth_token}'},
            )
            assert resp1.status_code == 200
            assert resp1.get_json()['status'] == 'ok'

            # Second trigger (should be caught by DB-level idempotency)
            resp2 = client.post(
                '/api/sos/trigger',
                json={'latitude': 19.1136, 'longitude': 72.8697},
                headers={'Authorization': f'Bearer {auth_token}'},
            )
            assert resp2.status_code == 200
            data = resp2.get_json()
            assert data['status'] == 'duplicate'


class TestSOSExotelWebhook:
    """Test Exotel webhook endpoint."""

    def test_exotel_missing_phone(self, app, client):
        """POST /api/sos without phone should return 400."""
        with app.app_context():
            resp = client.post('/api/sos', data={})
            assert resp.status_code == 400

    def test_exotel_invalid_phone(self, app, client):
        """POST /api/sos with invalid phone should return 400."""
        with app.app_context():
            resp = client.post('/api/sos', data={'CallFrom': '123'})
            assert resp.status_code == 400

    def test_exotel_valid_webhook(self, app, client, db, sample_user):
        """POST /api/sos with valid phone should create incident."""
        with app.app_context():
            resp = client.post('/api/sos', data={
                'CallFrom': '9123456789',
                'CallSid': 'test-call-001',
                'Status': 'completed',
            })
            assert resp.status_code == 200
            data = resp.get_json()
            assert data['status'] in ('ok', 'duplicate')


class TestSOSTwilioWebhook:
    """Test Twilio webhook endpoint."""

    def test_twilio_missing_phone(self, app, client):
        """POST /api/sos/twilio without phone should return 400."""
        import base64
        import hashlib
        import hmac

        with app.app_context():
            app.config['TWILIO_AUTH_TOKEN'] = 'test_twilio_token'
            app.config['BASE_URL'] = 'http://localhost'
            payload = {}
            request_url = 'http://localhost/api/sos/twilio'
            msg = request_url + ''.join(f'{k}{payload[k]}' for k in sorted(payload))
            sig = base64.b64encode(
                hmac.new(b'test_twilio_token', msg.encode(), hashlib.sha1).digest()
            ).decode()
            resp = client.post('/api/sos/twilio', data=payload, headers={'X-Twilio-Signature': sig})
            assert resp.status_code == 400

    def test_primary_endpoint_twilio_invalid_signature(self, app, client):
        """POST /api/sos with Twilio payload and bad signature should return 401."""
        with app.app_context():
            app.config['TWILIO_AUTH_TOKEN'] = 'test_twilio_token'
            app.config['BASE_URL'] = 'http://localhost'
            app.config['SOS_VOICE_PROVIDER_ORDER'] = 'twilio,kookoo,exotel'
            payload = {'From': '9123456789', 'CallSid': 'twilio-call-bad-001'}
            resp = client.post(
                '/api/sos',
                data=payload,
                headers={'X-Twilio-Signature': 'invalid'},
            )
            assert resp.status_code == 401
