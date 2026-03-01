def test_list_contacts_empty(client, auth_token):
    """List contacts for user with no contacts."""
    resp = client.get('/api/contacts', headers={'Authorization': f'Bearer {auth_token}'})
    assert resp.status_code == 200
    assert resp.get_json() == []


def test_add_contact_success(client, auth_token, db):
    """Add valid emergency contact."""
    resp = client.post('/api/contacts', json={
        'name': 'Emergency Contact',
        'phone': '9000000001',
        'relationship': 'Sister',
    }, headers={'Authorization': f'Bearer {auth_token}'})
    assert resp.status_code == 201
    data = resp.get_json()
    assert data['phone'] == '9000000001'


def test_add_contact_invalid_phone(client, auth_token):
    """Add contact with invalid phone returns 400."""
    resp = client.post('/api/contacts', json={
        'name': 'Bad Contact',
        'phone': '12345',
    }, headers={'Authorization': f'Bearer {auth_token}'})
    assert resp.status_code == 400


def test_add_contact_requires_auth(client):
    """Add contact without auth returns 401."""
    resp = client.post('/api/contacts', json={'name': 'X', 'phone': '9000000001'})
    assert resp.status_code == 401
