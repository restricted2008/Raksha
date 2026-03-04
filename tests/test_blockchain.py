"""Tests for blockchain evidence ledger."""
import hashlib
from app.services.blockchain_service import BlockchainService
from app.models.blockchain import BlockStatus


class TestBlockchainGenesis:
    """Genesis block tests."""

    def test_create_genesis_block(self, app, db):
        """Genesis block should be created with index 0."""
        with app.app_context():
            block = BlockchainService.create_genesis_block()
            expected_hash = hashlib.sha256(b'RAKSHA_GENESIS_BLOCK').hexdigest()
            assert block is not None
            assert block.block_index == 0
            assert block.evidence_hash == expected_hash
            assert block.previous_hash == '0' * 64
            assert block.status == BlockStatus.CONFIRMED

    def test_genesis_block_idempotent(self, app, db):
        """Creating genesis twice should return existing block."""
        with app.app_context():
            b1 = BlockchainService.create_genesis_block()
            b2 = BlockchainService.create_genesis_block()
            assert b1.id == b2.id

    def test_genesis_hash_starts_with_zeros(self, app, db):
        """Genesis block hash should satisfy difficulty requirement."""
        with app.app_context():
            block = BlockchainService.create_genesis_block()
            assert block.block_hash.startswith('0' * 4)


class TestBlockchainChaining:
    """Evidence chaining tests."""

    def test_add_evidence_block(self, app, db):
        """Adding evidence should create a new block linked to genesis."""
        with app.app_context():
            BlockchainService.create_genesis_block()
            block = BlockchainService.add_evidence_block(
                evidence_id=1,
                evidence_hash='abc123def456'
            )
            assert block.block_index == 1
            assert block.evidence_hash == 'abc123def456'

    def test_chain_linkage(self, app, db):
        """Each block's previous_hash should match prior block's hash."""
        with app.app_context():
            genesis = BlockchainService.create_genesis_block()
            b1 = BlockchainService.add_evidence_block(1, 'hash_a')
            b2 = BlockchainService.add_evidence_block(2, 'hash_b')

            assert b1.previous_hash == genesis.block_hash
            assert b2.previous_hash == b1.block_hash

    def test_blocks_have_unique_hashes(self, app, db):
        """Each block should have a unique hash."""
        with app.app_context():
            BlockchainService.create_genesis_block()
            b1 = BlockchainService.add_evidence_block(1, 'hash_x')
            b2 = BlockchainService.add_evidence_block(2, 'hash_y')
            assert b1.block_hash != b2.block_hash


class TestChainVerification:
    """Chain integrity verification tests."""

    def test_verify_empty_chain(self, app, db):
        """Empty chain should be valid."""
        with app.app_context():
            result = BlockchainService.verify_chain()
            assert result['valid'] is True

    def test_verify_valid_chain(self, app, db):
        """Properly built chain should verify successfully."""
        with app.app_context():
            BlockchainService.create_genesis_block()
            BlockchainService.add_evidence_block(1, 'a1b2c3')
            BlockchainService.add_evidence_block(2, 'd4e5f6')

            result = BlockchainService.verify_chain()
            assert result['valid'] is True
            assert result['length'] == 3
            assert len(result['errors']) == 0

    def test_verify_tampered_chain(self, app, db):
        """Tampered block should be detected."""
        with app.app_context():
            BlockchainService.create_genesis_block()
            block = BlockchainService.add_evidence_block(1, 'original_hash')
            # Tamper with the evidence hash
            block.evidence_hash = 'tampered_hash'
            db.session.commit()

            result = BlockchainService.verify_chain()
            assert result['valid'] is False
            assert len(result['errors']) > 0


class TestEvidenceVerification:
    """Single evidence verification tests."""

    def test_verify_evidence_success(self, app, db):
        """Correct hash should verify successfully."""
        with app.app_context():
            BlockchainService.create_genesis_block()
            BlockchainService.add_evidence_block(42, 'correct_hash')

            result = BlockchainService.verify_evidence(42, 'correct_hash')
            assert result['verified'] is True

    def test_verify_evidence_mismatch(self, app, db):
        """Wrong hash should fail verification."""
        with app.app_context():
            BlockchainService.create_genesis_block()
            BlockchainService.add_evidence_block(42, 'correct_hash')

            result = BlockchainService.verify_evidence(42, 'wrong_hash')
            assert result['verified'] is False

    def test_verify_nonexistent_evidence(self, app, db):
        """Non-existent evidence should return not-found."""
        with app.app_context():
            result = BlockchainService.verify_evidence(999, 'any_hash')
            assert result['verified'] is False


class TestBlockchainAPI:
    """Blockchain REST API endpoint tests."""

    def test_get_chain(self, client, app, db, auth_token):
        """GET /api/blockchain/chain should return chain data."""
        with app.app_context():
            BlockchainService.create_genesis_block()

        headers = {'Authorization': f'Bearer {auth_token}'}
        resp = client.get('/api/blockchain/chain', headers=headers)
        assert resp.status_code == 200
        data = resp.get_json()
        assert 'items' in data
        assert 'total' in data

    def test_verify_chain_endpoint(self, client, app, db, auth_token):
        """GET /api/blockchain/chain/verify should return validity."""
        with app.app_context():
            BlockchainService.create_genesis_block()

        headers = {'Authorization': f'Bearer {auth_token}'}
        resp = client.get('/api/blockchain/chain/verify', headers=headers)
        assert resp.status_code == 200
        data = resp.get_json()
        assert 'valid' in data

    def test_get_chain_stats(self, client, app, db, auth_token):
        """GET /api/blockchain/chain/stats should return stats."""
        with app.app_context():
            BlockchainService.create_genesis_block()

        headers = {'Authorization': f'Bearer {auth_token}'}
        resp = client.get('/api/blockchain/chain/stats', headers=headers)
        assert resp.status_code == 200
        data = resp.get_json()
        assert 'chain_length' in data

    def test_get_block_not_found(self, client, app, db, auth_token):
        """GET /api/blockchain/block/999 should return 404."""
        headers = {'Authorization': f'Bearer {auth_token}'}
        resp = client.get('/api/blockchain/block/999', headers=headers)
        assert resp.status_code == 404
