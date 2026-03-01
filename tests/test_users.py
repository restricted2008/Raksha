def test_register_user_success(client, db):
    """Register user with valid data."""
    resp = client.post('/api/users/register', json={
        'name': 'Priya Sharma',
        'phone': '9123456789',
    })
    assert resp.status_code == 201
    data = resp.get_json()
    assert data['user']['phone'] == '9123456789'
    assert 'aadhaar_hash' not in data['user']


def test_register_duplicate_phone(client, db, sample_user):
    """Register with duplicate phone returns 409."""
    resp = client.post('/api/users/register', json={
        'name': 'Another User',
        'phone': sample_user.phone,
    })
    assert resp.status_code == 409


def test_register_invalid_phone(client):
    """Register with invalid phone returns 400."""
    resp = client.post('/api/users/register', json={
        'name': 'Test',
        'phone': '1234567890',
    })
    assert resp.status_code == 400


def test_register_invalid_aadhaar(client):
    """Register with invalid Aadhaar format returns 400."""
    resp = client.post('/api/users/register', json={
        'name': 'Test',
        'phone': '9999999999',
        'aadhaar': '123',
    })
    assert resp.status_code == 400


def test_get_profile_requires_auth(client):
    """Get profile without token returns 401."""
    resp = client.get('/api/users/profile')
    assert resp.status_code == 401


def test_get_profile_success(client, sample_user, auth_token):
    """Get profile with valid token."""
    resp = client.get('/api/users/profile', headers={'Authorization': f'Bearer {auth_token}'})
    assert resp.status_code == 200
    data = resp.get_json()
    assert data['phone'] == sample_user.phone
    assert 'aadhaar_hash' not in data
