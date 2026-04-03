"""
RAKSHA Blockchain Evidence Service.
Implements a SHA-256 hash chain for tamper-proof evidence integrity.
Supports optional Ethereum anchoring for public verifiability.
"""
import hashlib
import json
import logging
import time
from datetime import datetime, timezone

from ..extensions import db
from ..models.blockchain import EvidenceBlock, BlockchainAuditLog, BlockStatus

logger = logging.getLogger(__name__)

# ── Genesis block constants ──
GENESIS_PREVIOUS_HASH = '0' * 64


def _get_difficulty() -> int:
    """Read mining difficulty from app config at runtime."""
    try:
        from flask import current_app
        return int(current_app.config.get('BLOCKCHAIN_DIFFICULTY', 4))
    except RuntimeError:
        return 4  # Outside app context (e.g. tests)


def _is_auto_anchor_enabled() -> bool:
    try:
        from flask import current_app
        return current_app.config.get('BLOCKCHAIN_AUTO_ANCHOR', False)
    except RuntimeError:
        return False


class BlockchainService:
    """
    Core blockchain service for evidence hash chain management.
    Each evidence file's SHA-256 hash is stored as a block,
    cryptographically linked to the previous block.
    """

    @staticmethod
    def _compute_block_hash(
        block_index: int,
        timestamp: str,
        evidence_hash: str,
        previous_hash: str,
        nonce: int,
    ) -> str:
        """Compute SHA-256 hash of block contents."""
        block_string = json.dumps({
            'index': block_index,
            'timestamp': timestamp,
            'evidence_hash': evidence_hash,
            'previous_hash': previous_hash,
            'nonce': nonce,
        }, sort_keys=True)
        return hashlib.sha256(block_string.encode()).hexdigest()

    @staticmethod
    def _mine_block(block_index, timestamp, evidence_hash, previous_hash) -> tuple:
        """
        Proof-of-work mining: find nonce where hash starts with DIFFICULTY zeros.
        Reads difficulty from app config at call time.
        Returns (block_hash, nonce).
        """
        difficulty = _get_difficulty()
        prefix = '0' * difficulty
        nonce = 0
        while True:
            block_hash = BlockchainService._compute_block_hash(
                block_index, timestamp, evidence_hash, previous_hash, nonce
            )
            if block_hash.startswith(prefix):
                return block_hash, nonce
            nonce += 1
            if nonce > 10_000_000:
                logger.warning(f"Mining exceeded 10M iterations for block #{block_index}")
                return block_hash, nonce

    @staticmethod
    def _compute_merkle_root(hashes: list[str]) -> str:
        """
        Compute Merkle root from a list of SHA-256 hashes.
        Single-hash tree returns the hash itself.
        """
        if not hashes:
            return hashlib.sha256(b'').hexdigest()
        if len(hashes) == 1:
            return hashes[0]

        # Pair and hash until single root
        layer = list(hashes)
        while len(layer) > 1:
            if len(layer) % 2 != 0:
                layer.append(layer[-1])  # Duplicate last for odd count
            next_layer = []
            for i in range(0, len(layer), 2):
                combined = layer[i] + layer[i + 1]
                next_layer.append(hashlib.sha256(combined.encode()).hexdigest())
            layer = next_layer
        return layer[0]

    @staticmethod
    def get_latest_block() -> EvidenceBlock | None:
        """Get the latest block in the chain."""
        return EvidenceBlock.query.order_by(
            EvidenceBlock.block_index.desc()
        ).first()

    @staticmethod
    def get_chain_length() -> int:
        """Get the total number of blocks in the chain."""
        return EvidenceBlock.query.count()

    @staticmethod
    def create_genesis_block() -> EvidenceBlock:
        """Create the genesis (first) block if it doesn't already exist."""
        existing = EvidenceBlock.query.filter_by(block_index=0).first()
        if existing:
            return existing

        now = datetime.now(timezone.utc).replace(tzinfo=None)
        timestamp = now.isoformat()
        evidence_hash = hashlib.sha256(b'RAKSHA_GENESIS_BLOCK').hexdigest()
        merkle_root = BlockchainService._compute_merkle_root([evidence_hash])

        block_hash, nonce = BlockchainService._mine_block(
            0, timestamp, evidence_hash, GENESIS_PREVIOUS_HASH
        )

        genesis = EvidenceBlock(
            block_index=0,
            timestamp=now,
            evidence_id=None,
            incident_id=None,
            evidence_hash=evidence_hash,
            previous_hash=GENESIS_PREVIOUS_HASH,
            block_hash=block_hash,
            nonce=nonce,
            merkle_root=merkle_root,
            status=BlockStatus.CONFIRMED,
            mined_by='raksha-genesis',
        )
        db.session.add(genesis)
        db.session.commit()

        _log_audit(None, None, 'mine', 'pass', {'type': 'genesis', 'hash': block_hash})
        logger.info(f"Genesis block created: {block_hash[:16]}...")
        return genesis

    @staticmethod
    def add_evidence_block(
        evidence_id: str,
        evidence_hash: str,
        incident_id: str = None,
    ) -> EvidenceBlock:
        """
        Add a new block to the chain for an evidence file.
        Mines the block with proof-of-work (difficulty from app config).
        Auto-anchors to Ethereum if BLOCKCHAIN_AUTO_ANCHOR=true.
        """
        latest = BlockchainService.get_latest_block()
        if not latest:
            latest = BlockchainService.create_genesis_block()

        new_index = latest.block_index + 1
        previous_hash = latest.block_hash
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        timestamp = now.isoformat()
        merkle_root = BlockchainService._compute_merkle_root([evidence_hash])

        start_time = time.time()
        block_hash, nonce = BlockchainService._mine_block(
            new_index, timestamp, evidence_hash, previous_hash
        )
        mine_time = time.time() - start_time

        block = EvidenceBlock(
            block_index=new_index,
            timestamp=now,
            evidence_id=str(evidence_id) if evidence_id is not None else None,
            incident_id=incident_id,
            evidence_hash=evidence_hash,
            previous_hash=previous_hash,
            block_hash=block_hash,
            nonce=nonce,
            merkle_root=merkle_root,
            status=BlockStatus.CONFIRMED,
            mined_by='raksha-node-1',
        )
        db.session.add(block)
        db.session.commit()

        _log_audit(block.id, str(evidence_id) if evidence_id else None, 'mine', 'pass', {
            'block_index': new_index,
            'mine_time_ms': round(mine_time * 1000, 2),
            'nonce': nonce,
            'difficulty': _get_difficulty(),
        })

        logger.info(
            f"Block #{new_index} mined in {mine_time:.3f}s "
            f"(difficulty={_get_difficulty()}) "
            f"hash={block_hash[:16]}... nonce={nonce}"
        )

        # Auto-anchor to Ethereum if configured
        if _is_auto_anchor_enabled():
            try:
                from .celery_tasks import anchor_block_ethereum
                anchor_block_ethereum.delay(block_hash)
                logger.info(f"Block #{new_index} queued for Ethereum anchoring")
            except Exception as e:
                logger.warning(f"Auto-anchor queue failed (non-fatal): {e}")

        return block

    @staticmethod
    def verify_chain() -> dict:
        """
        Verify the entire blockchain integrity.
        Returns verification result with any broken links.
        """
        blocks = EvidenceBlock.query.order_by(EvidenceBlock.block_index.asc()).all()
        if not blocks:
            return {'valid': True, 'length': 0, 'errors': []}

        difficulty = _get_difficulty()
        prefix = '0' * difficulty
        errors = []

        for i, block in enumerate(blocks):
            computed = BlockchainService._compute_block_hash(
                block.block_index,
                block.timestamp.isoformat() if block.timestamp else '',
                block.evidence_hash,
                block.previous_hash,
                block.nonce,
            )

            if computed != block.block_hash:
                errors.append({
                    'block_index': block.block_index,
                    'error': 'hash_mismatch',
                    'expected': computed[:16] + '...',
                    'actual': block.block_hash[:16] + '...',
                })

            # Verify proof-of-work
            if not block.block_hash.startswith(prefix):
                errors.append({
                    'block_index': block.block_index,
                    'error': 'pow_invalid',
                    'detail': f'Hash does not start with {difficulty} zeros',
                })

            # Check chain linkage (skip genesis)
            if i > 0:
                prev_block = blocks[i - 1]
                if block.previous_hash != prev_block.block_hash:
                    errors.append({
                        'block_index': block.block_index,
                        'error': 'broken_chain_link',
                        'expected_previous': prev_block.block_hash[:16] + '...',
                        'actual_previous': block.previous_hash[:16] + '...',
                    })

            if i == 0 and block.previous_hash != GENESIS_PREVIOUS_HASH:
                errors.append({
                    'block_index': 0,
                    'error': 'invalid_genesis',
                    'previous_hash': block.previous_hash,
                })

        result = {
            'valid': len(errors) == 0,
            'length': len(blocks),
            'latest_block': blocks[-1].block_hash if blocks else None,
            'errors': errors,
            'verified_at': datetime.now(timezone.utc).isoformat(),
        }

        _log_audit(
            None, None, 'verify',
            'pass' if result['valid'] else 'fail',
            {'length': len(blocks), 'errors_count': len(errors)}
        )

        return result

    @staticmethod
    def verify_evidence(evidence_id: str, current_hash: str) -> dict:
        """
        Verify a specific evidence file against the blockchain.
        Checks if the hash matches what was recorded on-chain.
        """
        block = EvidenceBlock.query.filter_by(evidence_id=str(evidence_id)).first()
        if not block:
            _log_audit(None, str(evidence_id), 'verify', 'fail', {'reason': 'not_on_chain'})
            return {
                'verified': False,
                'evidence_id': evidence_id,
                'reason': 'Evidence not found on blockchain',
                'on_chain': False,
            }

        is_match = block.evidence_hash == current_hash
        result = {
            'verified': is_match,
            'evidence_id': evidence_id,
            'on_chain': True,
            'block_index': block.block_index,
            'block_hash': block.block_hash,
            'merkle_root': block.merkle_root,
            'recorded_hash': block.evidence_hash,
            'current_hash': current_hash,
            'tampered': not is_match,
            'recorded_at': block.timestamp.isoformat() if block.timestamp else None,
        }

        _log_audit(
            block.id, str(evidence_id), 'verify',
            'pass' if is_match else 'tampered',
            {'match': is_match}
        )

        return result

    @staticmethod
    def get_evidence_chain(incident_id: str) -> list:
        """Get all blocks for a specific incident."""
        blocks = EvidenceBlock.query.filter_by(
            incident_id=incident_id
        ).order_by(EvidenceBlock.block_index.asc()).all()
        return [b.to_dict() for b in blocks]

    @staticmethod
    def get_block_by_index(index: int) -> EvidenceBlock | None:
        """Get a specific block by index."""
        return EvidenceBlock.query.filter_by(block_index=index).first()

    @staticmethod
    def get_full_chain(page: int = 1, per_page: int = 50) -> dict:
        """Get the full blockchain with pagination."""
        from ..utils.helpers import paginate_query
        query = EvidenceBlock.query.order_by(EvidenceBlock.block_index.desc())
        return paginate_query(query, page, per_page)

    @staticmethod
    def export_chain() -> list:
        """Export the entire chain as a list of dicts for external verification."""
        blocks = EvidenceBlock.query.order_by(EvidenceBlock.block_index.asc()).all()
        return [b.to_dict() for b in blocks]

    @staticmethod
    def get_audit_log(page: int = 1, per_page: int = 50) -> dict:
        """Get blockchain audit log with pagination."""
        from ..utils.helpers import paginate_query
        query = BlockchainAuditLog.query.order_by(BlockchainAuditLog.timestamp.desc())
        return paginate_query(query, page, per_page)

    @staticmethod
    def anchor_to_ethereum(block_hash: str) -> dict:
        """
        Anchor a block hash to Ethereum for public verifiability.
        Uses a data transaction to store the hash on-chain.
        """
        try:
            from flask import current_app
            eth_rpc = current_app.config.get('ETHEREUM_RPC_URL', '')
            eth_key = current_app.config.get('ETHEREUM_PRIVATE_KEY', '')

            if not eth_rpc or not eth_key:
                return {
                    'anchored': False,
                    'reason': 'Ethereum not configured (set ETHEREUM_RPC_URL and ETHEREUM_PRIVATE_KEY)',
                    'block_hash': block_hash,
                }

            from web3 import Web3
            from eth_account import Account

            w3 = Web3(Web3.HTTPProvider(eth_rpc))
            if not w3.is_connected():
                return {
                    'anchored': False,
                    'reason': 'Cannot connect to Ethereum node',
                    'block_hash': block_hash,
                }

            account = Account.from_key(eth_key)
            nonce = w3.eth.get_transaction_count(account.address)

            tx = {
                'nonce': nonce,
                'to': account.address,
                'value': 0,
                'gas': 25000,
                'gasPrice': w3.eth.gas_price,
                'data': bytes.fromhex(block_hash),  # Fixed: was w3.to_bytes(hexstr=...) which needs 0x prefix
                'chainId': w3.eth.chain_id,
            }

            signed = account.sign_transaction(tx)
            tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)

            block = EvidenceBlock.query.filter_by(block_hash=block_hash).first()
            if block:
                block.tx_hash = tx_hash.hex()
                db.session.commit()

            _log_audit(
                block.id if block else None, None, 'anchor', 'pass',
                {'tx_hash': tx_hash.hex(), 'chain_id': w3.eth.chain_id}
            )

            logger.info(f"Anchored block {block_hash[:16]}... to Ethereum tx: {tx_hash.hex()}")
            return {
                'anchored': True,
                'block_hash': block_hash,
                'tx_hash': tx_hash.hex(),
                'network': 'ethereum',
                'chain_id': w3.eth.chain_id,
            }

        except ImportError:
            return {
                'anchored': False,
                'reason': 'web3 package not installed',
                'block_hash': block_hash,
            }
        except Exception as e:
            logger.error(f"Ethereum anchoring failed: {e}")
            return {
                'anchored': False,
                'reason': str(e),
                'block_hash': block_hash,
            }


def _log_audit(block_id, evidence_id, action, result, details=None):
    """Helper to write blockchain audit log."""
    try:
        log = BlockchainAuditLog(
            block_id=block_id,
            evidence_id=evidence_id,
            action=action,
            result=result,
            details=details or {},
            performed_by='system',
        )
        db.session.add(log)
        db.session.commit()
    except Exception as e:
        logger.error(f"Failed to write audit log: {e}")
