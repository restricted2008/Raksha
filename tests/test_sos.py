import pytest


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
        'CallFrom': '9876543210',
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
