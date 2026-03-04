"""
Blockchain Evidence Ledger Model.
Immutable SHA-256 hash chain for tamper-proof evidence tracking.
Each block links to the previous block's hash, forming a chain.
"""
import uuid
import enum
from datetime import datetime, timezone
from ..extensions import db


class BlockStatus(str, enum.Enum):
    CONFIRMED = 'confirmed'
    PENDING = 'pending'
    FAILED = 'failed'


class EvidenceBlock(db.Model):
    """
    Immutable evidence block in the RAKSHA blockchain.
    Each block stores the SHA-256 hash of an evidence file
    plus the hash of the previous block, forming a chain.
    """
    __tablename__ = 'evidence_blocks'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    block_index = db.Column(db.Integer, nullable=False, unique=True, index=True)
    timestamp = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    # Evidence link
    evidence_id = db.Column(
        db.String(36),
        db.ForeignKey('evidence.id', ondelete='SET NULL'),
        nullable=True,
        index=True
    )
    incident_id = db.Column(db.String(36), nullable=True, index=True)

    # Hash chain
    evidence_hash = db.Column(db.String(64), nullable=False)   # SHA-256 of evidence data
    previous_hash = db.Column(db.String(64), nullable=False)   # Hash of previous block
    block_hash = db.Column(db.String(64), nullable=False, unique=True, index=True)  # This block's hash
    nonce = db.Column(db.Integer, default=0, nullable=False)    # Proof-of-work nonce

    # Merkle tree support
    merkle_root = db.Column(db.String(64), nullable=True)

    # Metadata
    status = db.Column(
        db.Enum(BlockStatus, values_callable=lambda x: [e.value for e in x]),
        default=BlockStatus.CONFIRMED,
        nullable=False
    )
    mined_by = db.Column(db.String(100), default='raksha-node-1', nullable=False)
    tx_hash = db.Column(db.String(66), nullable=True)  # Optional Ethereum tx hash

    created_at = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    # Relationships
    evidence = db.relationship('Evidence', backref='block', lazy='select')

    def to_dict(self):
        return {
            'id': self.id,
            'block_index': self.block_index,
            'timestamp': self.timestamp.isoformat() if self.timestamp else None,
            'evidence_id': self.evidence_id,
            'incident_id': self.incident_id,
            'evidence_hash': self.evidence_hash,
            'previous_hash': self.previous_hash,
            'block_hash': self.block_hash,
            'nonce': self.nonce,
            'merkle_root': self.merkle_root,
            'status': self.status.value if self.status else None,
            'mined_by': self.mined_by,
            'tx_hash': self.tx_hash,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self):
        return f'<EvidenceBlock #{self.block_index} hash={self.block_hash[:12]}...>'


class BlockchainAuditLog(db.Model):
    """
    Audit log for all blockchain verification events.
    Tracks who verified what, and the result.
    """
    __tablename__ = 'blockchain_audit_logs'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    block_id = db.Column(db.String(36), nullable=True, index=True)
    evidence_id = db.Column(db.String(36), nullable=True, index=True)
    action = db.Column(db.String(50), nullable=False)  # 'verify', 'mine', 'anchor'
    result = db.Column(db.String(20), nullable=False)  # 'pass', 'fail', 'tampered'
    details = db.Column(db.JSON, nullable=True)
    performed_by = db.Column(db.String(100), nullable=True)
    timestamp = db.Column(
        db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    def to_dict(self):
        return {
            'id': self.id,
            'block_id': self.block_id,
            'evidence_id': self.evidence_id,
            'action': self.action,
            'result': self.result,
            'details': self.details,
            'performed_by': self.performed_by,
            'timestamp': self.timestamp.isoformat() if self.timestamp else None,
        }
