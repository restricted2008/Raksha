import base64
import hashlib
import hmac


def test_sos_webhook_missing_phone(client):
    """SOS webhook with no phone returns 400."""
    resp = client.post('/api/sos', json={})
    assert resp.status_code == 400


def test_sos_webhook_invalid_phone(client):
    """SOS webhook with invalid phone returns 400."""
    resp = client.post('/api/sos', data={'CallFrom': '1234'})
    assert resp.status_code == 400


def test_sos_webhook_valid(client, db):
    """SOS webhook with valid phone creates incident."""
    resp = client.post('/api/sos', data={
        'CallFrom': '9123456789',
        'Status': 'completed',
        'CallSid': 'test-call-123',
    })
    assert resp.status_code == 200
    data = resp.get_json()
    assert data['status'] == 'ok'
    assert 'incident_id' in data


def test_get_incident_status_not_found(client, auth_token):
    """Get incident status for non-existent ID returns 404."""
    resp = client.get(
        '/api/sos/status/00000000-0000-0000-0000-000000000000',
        headers={'Authorization': f'Bearer {auth_token}'}
    )
    assert resp.status_code == 404


def _twilio_signature(base_url: str, path: str, params: dict, token: str) -> str:
    request_url = f"{base_url}{path}"
    payload = request_url + ''.join(f"{k}{params[k]}" for k in sorted(params))
    digest = hmac.new(token.encode(), payload.encode(), hashlib.sha1).digest()
    return base64.b64encode(digest).decode()


def test_twilio_webhook_valid_signature(app, client):
    """Twilio webhook with valid signature creates incident."""
    with app.app_context():
        app.config['TWILIO_AUTH_TOKEN'] = 'test_twilio_token'
        app.config['BASE_URL'] = 'http://localhost'

        payload = {
            'From': '9123456789',
            'CallSid': 'twilio-call-001',
            'CallStatus': 'completed',
        }
        sig = _twilio_signature('http://localhost', '/api/sos/twilio', payload, 'test_twilio_token')
        resp = client.post(
            '/api/sos/twilio',
            data=payload,
            headers={'X-Twilio-Signature': sig},
        )
        assert resp.status_code == 200
        data = resp.get_json()
        assert data['status'] in ('ok', 'duplicate')


def test_twilio_webhook_invalid_signature(app, client):
    """Twilio webhook with invalid signature is rejected."""
    with app.app_context():
        app.config['TWILIO_AUTH_TOKEN'] = 'test_twilio_token'
        app.config['BASE_URL'] = 'http://localhost'

        resp = client.post(
            '/api/sos/twilio',
            data={'From': '9123456789', 'CallSid': 'twilio-call-002'},
            headers={'X-Twilio-Signature': 'invalid'},
        )
        assert resp.status_code == 401


def test_primary_sos_endpoint_accepts_twilio_first(app, client):
    """Primary /api/sos endpoint should accept Twilio as primary provider."""
    with app.app_context():
        app.config['TWILIO_AUTH_TOKEN'] = 'test_twilio_token'
        app.config['BASE_URL'] = 'http://localhost'
        app.config['SOS_VOICE_PROVIDER_ORDER'] = 'twilio,kookoo,exotel'

        payload = {
            'From': '9123456789',
            'CallSid': 'twilio-primary-001',
            'CallStatus': 'completed',
        }
        sig = _twilio_signature('http://localhost', '/api/sos', payload, 'test_twilio_token')
        resp = client.post(
            '/api/sos',
            data=payload,
            headers={'X-Twilio-Signature': sig},
        )
        assert resp.status_code == 200
        data = resp.get_json()
        assert data['status'] in ('ok', 'duplicate')
