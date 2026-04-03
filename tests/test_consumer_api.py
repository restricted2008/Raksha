"""
Tests for Consumer API - SOS trigger and evidence chain.
"""
import pytest
from uuid import uuid4
from app import create_app
from app.extensions import db
from app.models import User, Incident, TriggerType, IncidentStatus
from app.models.evidence import Evidence, EvidenceType
from app.models.contact import EmergencyContact
from flask_jwt_extended import create_access_token
from datetime import datetime, timezone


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
def consumer_user(app):
    """Create a regular consumer user."""
    with app.app_context():
        user = User(
            phone=f'+91{uuid4().int % 10**10:010d}',
            name='Test Consumer',
            is_active=True,
            is_verified=True,
        )
        db.session.add(user)
        db.session.commit()
        
        return {
            'id': user.id,
            'phone': user.phone,
            'name': user.name,
        }


@pytest.fixture
def consumer_token(app, consumer_user):
    """Generate JWT token for consumer."""
    with app.app_context():
        return create_access_token(
            identity=str(consumer_user['id']),
            additional_claims={'user_type': 'user'}
        )


@pytest.fixture
def sample_incident(app, consumer_user):
    """Create a sample incident for testing."""
    with app.app_context():
        incident = Incident(
            user_id=consumer_user['id'],
            source_phone=consumer_user['phone'],
            trigger_type=TriggerType.APP,
            status=IncidentStatus.ACTIVE,
            latitude=19.0760,
            longitude=72.8777,
            location_zone='Mumbai, Maharashtra',
        )
        db.session.add(incident)
        db.session.commit()
        
        return {'id': incident.id}


@pytest.fixture
def sample_evidence(app, sample_incident):
    """Create sample evidence for an incident."""
    with app.app_context():
        evidence = Evidence(
            incident_id=sample_incident['id'],
            type=EvidenceType.LOCATION,
            sha256_hash='a' * 64,
            timestamp=datetime.now(timezone.utc),
        )
        db.session.add(evidence)
        db.session.commit()
        
        return {'id': evidence.id}


class TestConsumerSOSTrigger:
    """Test SOS trigger with code validation."""

    def test_sos_trigger_valid_code_000(self, client, app, consumer_token):
        """Test SOS trigger succeeds with code 000."""
        resp = client.post(
            '/api/consumer/sos/trigger',
            json={
                'code': '000',
                'latitude': 19.0760,
                'longitude': 72.8777,
            },
            headers={'Authorization': f'Bearer {consumer_token}'}
        )
        assert resp.status_code == 201
        data = resp.get_json()
        assert data['success'] is True
        assert 'incident_id' in data
        assert data['status'] == 'ACTIVE'

    def test_sos_trigger_invalid_code_123(self, client, app, consumer_token):
        """Test SOS trigger fails with invalid code 123."""
        resp = client.post(
            '/api/consumer/sos/trigger',
            json={'code': '123'},
            headers={'Authorization': f'Bearer {consumer_token}'}
        )
        assert resp.status_code == 400
        data = resp.get_json()
        assert data['success'] is False
        assert 'Invalid SOS code' in data['error']

    def test_sos_trigger_invalid_code_911(self, client, app, consumer_token):
        """Test SOS trigger fails with code 911."""
        resp = client.post(
            '/api/consumer/sos/trigger',
            json={'code': '911'},
            headers={'Authorization': f'Bearer {consumer_token}'}
        )
        assert resp.status_code == 400
        data = resp.get_json()
        assert data['success'] is False

    def test_sos_trigger_invalid_code_empty(self, client, app, consumer_token):
        """Test SOS trigger fails with empty code."""
        resp = client.post(
            '/api/consumer/sos/trigger',
            json={'code': ''},
            headers={'Authorization': f'Bearer {consumer_token}'}
        )
        assert resp.status_code == 400

    def test_sos_trigger_invalid_code_text(self, client, app, consumer_token):
        """Test SOS trigger fails with text code."""
        resp = client.post(
            '/api/consumer/sos/trigger',
            json={'code': 'help'},
            headers={'Authorization': f'Bearer {consumer_token}'}
        )
        assert resp.status_code == 400

    def test_sos_trigger_requires_auth(self, client):
        """Test SOS trigger requires authentication."""
        resp = client.post(
            '/api/consumer/sos/trigger',
            json={'code': '000'}
        )
        assert resp.status_code == 401

    def test_sos_cancel_success(self, client, app, consumer_token, sample_incident):
        """Test cancelling active SOS."""
        resp = client.post(
            f'/api/consumer/sos/cancel/{sample_incident["id"]}',
            headers={'Authorization': f'Bearer {consumer_token}'}
        )
        assert resp.status_code == 200
        data = resp.get_json()
        assert data['success'] is True
        assert data['status'] == 'CANCELLED'


class TestConsumerEvidenceChain:
    """Test consumer evidence chain (timestamps + coordinates only)."""

    def test_evidence_chain_shows_timestamps(self, client, app, consumer_token, sample_incident, sample_evidence):
        """Test evidence chain returns timestamps."""
        resp = client.get(
            f'/api/consumer/incidents/{sample_incident["id"]}/evidence-chain',
            headers={'Authorization': f'Bearer {consumer_token}'}
        )
        assert resp.status_code == 200
        data = resp.get_json()
        assert data['success'] is True
        assert 'evidence_chain' in data
        
        chain = data['evidence_chain']
        assert 'timeline' in chain
        assert 'incident_location' in chain
        
        # Should have timestamps
        if chain['timeline']:
            assert 'timestamp' in chain['timeline'][0]

    def test_evidence_chain_shows_coordinates(self, client, app, consumer_token, sample_incident):
        """Test evidence chain returns incident coordinates."""
        resp = client.get(
            f'/api/consumer/incidents/{sample_incident["id"]}/evidence-chain',
            headers={'Authorization': f'Bearer {consumer_token}'}
        )
        assert resp.status_code == 200
        data = resp.get_json()
        
        location = data['evidence_chain']['incident_location']
        assert location is not None
        assert 'latitude' in location
        assert 'longitude' in location

    def test_evidence_chain_no_sensitive_data(self, client, app, consumer_token, sample_incident, sample_evidence):
        """Test evidence chain does NOT expose sensitive evidence details."""
        resp = client.get(
            f'/api/consumer/incidents/{sample_incident["id"]}/evidence-chain',
            headers={'Authorization': f'Bearer {consumer_token}'}
        )
        assert resp.status_code == 200
        data = resp.get_json()
        
        # Should NOT contain file URLs or hashes
        chain_str = str(data)
        assert 'sha256' not in chain_str.lower()
        assert 'file_url' not in chain_str.lower()
        assert 'encryption' not in chain_str.lower()

    def test_evidence_chain_requires_ownership(self, client, app, sample_incident):
        """Test evidence chain requires incident ownership."""
        # Create a different user
        with app.app_context():
            other_user = User(
                phone=f'+91{uuid4().int % 10**10:010d}',
                name='Other User',
                is_active=True,
            )
            db.session.add(other_user)
            db.session.commit()
            
            other_token = create_access_token(
                identity=str(other_user.id),
                additional_claims={'user_type': 'user'}
            )
        
        resp = client.get(
            f'/api/consumer/incidents/{sample_incident["id"]}/evidence-chain',
            headers={'Authorization': f'Bearer {other_token}'}
        )
        assert resp.status_code == 403


class TestConsumerLocationTimeline:
    """Test location timeline endpoint."""

    def test_location_timeline_shows_sos_location(self, client, app, consumer_token, sample_incident):
        """Test location timeline includes SOS trigger location."""
        resp = client.get(
            f'/api/consumer/incidents/{sample_incident["id"]}/location-timeline',
            headers={'Authorization': f'Bearer {consumer_token}'}
        )
        assert resp.status_code == 200
        data = resp.get_json()
        assert data['success'] is True
        
        timeline = data['location_timeline']
        assert len(timeline) >= 1
        assert timeline[0]['event'] == 'SOS Triggered'
        assert 'latitude' in timeline[0]
        assert 'longitude' in timeline[0]
        assert 'timestamp' in timeline[0]


class TestConsumerIncidents:
    """Test consumer incident management."""

    def test_list_incidents(self, client, app, consumer_token, sample_incident):
        """Test listing consumer's incidents."""
        resp = client.get(
            '/api/consumer/incidents',
            headers={'Authorization': f'Bearer {consumer_token}'}
        )
        assert resp.status_code == 200
        data = resp.get_json()
        assert data['success'] is True
        assert 'incidents' in data
        assert data['total'] >= 1

    def test_get_incident_status(self, client, app, consumer_token, sample_incident):
        """Test getting incident status."""
        resp = client.get(
            f'/api/consumer/incidents/{sample_incident["id"]}',
            headers={'Authorization': f'Bearer {consumer_token}'}
        )
        assert resp.status_code == 200
        data = resp.get_json()
        assert data['success'] is True
        assert data['incident']['status'] == 'active'


class TestConsumerContacts:
    """Test emergency contacts management."""

    def test_add_contact(self, client, app, consumer_token):
        """Test adding emergency contact."""
        resp = client.post(
            '/api/consumer/contacts',
            json={
                'name': 'Emergency Contact',
                'phone': '+919876543210',
                'relationship': 'Family',
            },
            headers={'Authorization': f'Bearer {consumer_token}'}
        )
        assert resp.status_code == 201
        data = resp.get_json()
        assert data['success'] is True
        assert 'contact' in data

    def test_add_contact_invalid_phone(self, client, app, consumer_token):
        """Test adding contact with invalid phone fails."""
        resp = client.post(
            '/api/consumer/contacts',
            json={
                'name': 'Test',
                'phone': 'invalid',
            },
            headers={'Authorization': f'Bearer {consumer_token}'}
        )
        assert resp.status_code == 400

    def test_list_contacts(self, client, app, consumer_token):
        """Test listing contacts."""
        resp = client.get(
            '/api/consumer/contacts',
            headers={'Authorization': f'Bearer {consumer_token}'}
        )
        assert resp.status_code == 200
        data = resp.get_json()
        assert data['success'] is True
        assert 'contacts' in data


class TestConsumerBlockchainVerification:
    """Test blockchain verification for consumers."""

    def test_verify_incident(self, client, app, consumer_token, sample_incident, sample_evidence):
        """Test verifying incident blockchain status."""
        resp = client.get(
            f'/api/consumer/incidents/{sample_incident["id"]}/verify',
            headers={'Authorization': f'Bearer {consumer_token}'}
        )
        assert resp.status_code == 200
        data = resp.get_json()
        assert data['success'] is True
        assert 'verification' in data
        assert 'total_evidence' in data['verification']


class TestConsumerProfile:
    """Test consumer profile endpoints."""

    def test_get_profile(self, client, app, consumer_token, consumer_user):
        """Test getting consumer profile."""
        resp = client.get(
            '/api/consumer/profile',
            headers={'Authorization': f'Bearer {consumer_token}'}
        )
        assert resp.status_code == 200
        data = resp.get_json()
        assert data['success'] is True
        assert data['profile']['name'] == consumer_user['name']

    def test_update_profile(self, client, app, consumer_token):
        """Test updating profile."""
        resp = client.patch(
            '/api/consumer/profile',
            json={'name': 'Updated Name'},
            headers={'Authorization': f'Bearer {consumer_token}'}
        )
        assert resp.status_code == 200
        data = resp.get_json()
        assert data['success'] is True
