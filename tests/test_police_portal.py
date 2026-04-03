"""
Tests for Police Portal API and Blockchain Evidence access control.
"""
import pytest
from uuid import uuid4
from app import create_app
from app.extensions import db
from app.models import User, Incident, TriggerType, IncidentStatus
from app.models.gov_user import GovUser, GovDepartment, GovRank
from flask_jwt_extended import create_access_token


@pytest.fixture
def app():
    app = create_app('testing')
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def police_user(app):
    """Create a verified police department user."""
    with app.app_context():
        user = GovUser(
            employee_id=f'PO{uuid4().hex[:8].upper()}',
            email=f'police_{uuid4().hex[:8]}@gov.in',
            phone=f'+91{uuid4().int % 10**10:010d}',
            name='Test Police Officer',
            department=GovDepartment.POLICE,
            rank=GovRank.INSPECTOR,
            station_name='Test Police Station',
            district='Mumbai',
            state='Maharashtra',
            is_verified=True,
            is_active=True,
            can_view_evidence=True,
            can_download_reports=True,
            can_assign_cases=True,
        )
        user.set_password('TestPass123!')
        db.session.add(user)
        db.session.commit()
        
        # Store values needed outside context
        user_data = {
            'id': user.id,
            'email': user.email,
            'department': user.department.value,
        }
        return user_data


@pytest.fixture
def non_police_gov_user(app):
    """Create a verified government user from non-police department."""
    with app.app_context():
        user = GovUser(
            employee_id=f'WC{uuid4().hex[:8].upper()}',
            email=f'wcw_{uuid4().hex[:8]}@gov.in',
            phone=f'+91{uuid4().int % 10**10:010d}',
            name='Women & Child Welfare Officer',
            department=GovDepartment.WOMEN_CHILD,
            rank=GovRank.OFFICER,
            district='Mumbai',
            state='Maharashtra',
            is_verified=True,
            is_active=True,
            can_view_evidence=True,
        )
        user.set_password('TestPass123!')
        db.session.add(user)
        db.session.commit()
        
        user_data = {
            'id': user.id,
            'email': user.email,
        }
        return user_data


@pytest.fixture
def regular_user(app):
    """Create a regular (non-government) user."""
    with app.app_context():
        user = User(
            phone=f'+91{uuid4().int % 10**10:010d}',
            name='Regular User',
            is_active=True,
        )
        db.session.add(user)
        db.session.commit()
        
        user_data = {
            'id': user.id,
            'phone': user.phone,
        }
        return user_data


@pytest.fixture
def sample_incident(app, regular_user):
    """Create a sample incident for testing."""
    with app.app_context():
        incident = Incident(
            user_id=regular_user['id'],
            source_phone=regular_user['phone'],
            trigger_type=TriggerType.MISSED_CALL,
            status=IncidentStatus.ACTIVE,
            latitude=19.0760,
            longitude=72.8777,
            location_zone='Mumbai, Maharashtra',
        )
        db.session.add(incident)
        db.session.commit()
        
        incident_data = {
            'id': incident.id,
        }
        return incident_data


def get_police_token(app, police_user):
    """Generate JWT token for police user."""
    with app.app_context():
        return create_access_token(
            identity=str(police_user['id']),
            additional_claims={
                'user_type': 'gov',
                'department': 'police',
            }
        )


def get_regular_token(app, regular_user):
    """Generate JWT token for regular user."""
    with app.app_context():
        return create_access_token(
            identity=str(regular_user['id']),
            additional_claims={
                'user_type': 'user',
            }
        )


class TestPolicePortalAuth:
    """Test police portal authentication."""

    def test_police_login_success(self, client, app, police_user):
        """Test successful police login."""
        with app.app_context():
            resp = client.post('/api/police/auth/login', json={
                'email': police_user['email'],
                'password': 'TestPass123!',
            })
            assert resp.status_code == 200
            data = resp.get_json()
            assert data['success'] is True
            assert 'token' in data
            assert data['user']['department'] == 'police'

    def test_police_login_wrong_department(self, client, app, non_police_gov_user):
        """Test login fails for non-police government users."""
        with app.app_context():
            resp = client.post('/api/police/auth/login', json={
                'email': non_police_gov_user['email'],
                'password': 'TestPass123!',
            })
            assert resp.status_code == 403
            data = resp.get_json()
            assert 'Police department' in data['error']

    def test_police_login_invalid_credentials(self, client):
        """Test login fails with invalid credentials."""
        resp = client.post('/api/police/auth/login', json={
            'email': 'nonexistent@gov.in',
            'password': 'wrong',
        })
        assert resp.status_code == 401


class TestPoliceNearestStations:
    """Test nearest police station lookup."""

    def test_nearest_stations_requires_auth(self, client):
        """Test that nearest stations endpoint requires authentication."""
        resp = client.get('/api/police/nearest-stations?lat=19.0760&lng=72.8777')
        assert resp.status_code == 401

    def test_nearest_stations_requires_police(self, client, app, regular_user):
        """Test that nearest stations endpoint requires police auth."""
        token = get_regular_token(app, regular_user)
        resp = client.get(
            '/api/police/nearest-stations?lat=19.0760&lng=72.8777',
            headers={'Authorization': f'Bearer {token}'}
        )
        assert resp.status_code == 403

    def test_nearest_stations_success(self, client, app, police_user):
        """Test successful nearest stations lookup (demo fallback)."""
        token = get_police_token(app, police_user)
        resp = client.get(
            '/api/police/nearest-stations?lat=19.0760&lng=72.8777',
            headers={'Authorization': f'Bearer {token}'}
        )
        assert resp.status_code == 200
        data = resp.get_json()
        assert data['success'] is True
        assert 'stations' in data
        # Demo fallback should return stations
        assert data['source'] == 'demo_fallback'

    def test_nearest_stations_missing_coords(self, client, app, police_user):
        """Test nearest stations fails without coordinates."""
        token = get_police_token(app, police_user)
        resp = client.get(
            '/api/police/nearest-stations',
            headers={'Authorization': f'Bearer {token}'}
        )
        assert resp.status_code == 400


class TestBlockchainEvidenceAccess:
    """Test blockchain evidence access control."""

    def test_evidence_requires_gov_auth(self, client, app, regular_user, sample_incident):
        """Test that blockchain evidence requires government authentication."""
        token = get_regular_token(app, regular_user)
        with app.app_context():
            resp = client.post(
                f'/api/blockchain-evidence/compile/{sample_incident["id"]}',
                headers={'Authorization': f'Bearer {token}'}
            )
            assert resp.status_code == 403
            data = resp.get_json()
            assert 'authentication required' in data['error']

    def test_evidence_accessible_to_police(self, client, app, police_user, sample_incident):
        """Test that police can access blockchain evidence."""
        token = get_police_token(app, police_user)
        with app.app_context():
            resp = client.post(
                f'/api/blockchain-evidence/compile/{sample_incident["id"]}',
                headers={'Authorization': f'Bearer {token}'}
            )
            # May be 200 or 500 depending on evidence availability
            # But NOT 403 (access denied)
            assert resp.status_code != 403

    def test_fir_backward_compat_route(self, client, app, police_user, sample_incident):
        """Test that /api/fir route still works (backward compatibility)."""
        token = get_police_token(app, police_user)
        with app.app_context():
            resp = client.post(
                f'/api/fir/compile/{sample_incident["id"]}',
                headers={'Authorization': f'Bearer {token}'}
            )
            # Should not be 404 (route exists)
            assert resp.status_code != 404


class TestPoliceIncidentLocation:
    """Test incident location tracking for police."""

    def test_get_incident_location(self, client, app, police_user, sample_incident):
        """Test getting incident location details."""
        token = get_police_token(app, police_user)
        with app.app_context():
            resp = client.get(
                f'/api/police/incidents/{sample_incident["id"]}/location',
                headers={'Authorization': f'Bearer {token}'}
            )
            assert resp.status_code == 200
            data = resp.get_json()
            assert data['success'] is True
            assert 'location' in data
            assert data['location']['latitude'] is not None
            assert data['location']['longitude'] is not None

    def test_incident_location_invalid_id(self, client, app, police_user):
        """Test getting location with invalid incident ID."""
        token = get_police_token(app, police_user)
        resp = client.get(
            '/api/police/incidents/invalid-uuid/location',
            headers={'Authorization': f'Bearer {token}'}
        )
        assert resp.status_code == 400

    def test_assign_station_to_incident(self, client, app, police_user, sample_incident):
        """Test auto-assigning nearest station to incident."""
        token = get_police_token(app, police_user)
        with app.app_context():
            resp = client.post(
                f'/api/police/incidents/{sample_incident["id"]}/assign-station',
                headers={'Authorization': f'Bearer {token}'}
            )
            assert resp.status_code == 200
            data = resp.get_json()
            assert data['success'] is True
            assert 'assigned_station' in data


class TestPoliceDashboard:
    """Test police dashboard endpoints."""

    def test_dashboard_stats(self, client, app, police_user):
        """Test getting dashboard statistics."""
        token = get_police_token(app, police_user)
        resp = client.get(
            '/api/police/dashboard/stats',
            headers={'Authorization': f'Bearer {token}'}
        )
        assert resp.status_code == 200
        data = resp.get_json()
        assert data['success'] is True
        assert 'stats' in data
        assert 'total_incidents' in data['stats']
        assert 'active_sos' in data['stats']

    def test_list_incidents(self, client, app, police_user, sample_incident):
        """Test listing incidents for police."""
        token = get_police_token(app, police_user)
        with app.app_context():
            resp = client.get(
                '/api/police/incidents',
                headers={'Authorization': f'Bearer {token}'}
            )
            assert resp.status_code == 200
            data = resp.get_json()
            assert data['success'] is True
            assert 'incidents' in data
            assert 'total' in data
