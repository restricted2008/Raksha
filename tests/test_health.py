def test_health_check(client):
    """Test health endpoint returns 200."""
    resp = client.get('/health')
    assert resp.status_code == 200
    data = resp.get_json()
    assert 'status' in data
