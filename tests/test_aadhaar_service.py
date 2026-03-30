"""Tests for Aadhaar verification service (Setu/Signzy mock)."""
import pytest
from app.services.aadhaar_service import (
    initiate_otp,
    verify_otp,
    DevMockProvider,
    _get_provider,
)


class TestDevMockProvider:
    """Test the dev mock Aadhaar provider."""

    def test_initiate_otp_success(self):
        provider = DevMockProvider()
        result = provider.initiate_otp('hashed_aadhaar_123')
        assert result['success'] is True
        assert result['provider'] == 'dev_mock'
        assert 'txn_id' in result
        assert result['txn_id'].startswith('mock-txn-')

    def test_verify_otp_valid(self):
        provider = DevMockProvider()
        result = provider.verify_otp('123456', 'mock-txn-abc')
        assert result['success'] is True
        assert result['verified'] is True

    def test_verify_otp_invalid(self):
        provider = DevMockProvider()
        result = provider.verify_otp('999999', 'mock-txn-abc')
        assert result['success'] is True
        assert result['verified'] is False

    def test_verify_otp_test_code(self):
        provider = DevMockProvider()
        result = provider.verify_otp('000000', 'mock-txn-abc')
        assert result['verified'] is True


class TestAadhaarService:
    """Test the main Aadhaar service integration layer."""

    def test_get_provider_defaults_to_mock(self, app):
        """Without Setu/Signzy keys, should default to DevMockProvider."""
        with app.app_context():
            provider = _get_provider()
            assert provider.name == 'dev_mock'

    def test_initiate_otp(self, app):
        with app.app_context():
            result = initiate_otp('hashed_aadhaar_xyz', '9876543210')
            assert result['success'] is True
            assert result['provider'] == 'dev_mock'

    def test_verify_otp(self, app):
        with app.app_context():
            result = verify_otp('hashed_aadhaar_xyz', '123456', 'mock-txn-abc')
            assert result['success'] is True
            assert result['verified'] is True
