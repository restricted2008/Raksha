"""
Blockchain API endpoints for evidence chain management.
Provides verification, chain browsing, Ethereum anchoring, and audit log.
"""
import logging
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required
from ..extensions import db, limiter
from ..services.blockchain_service import BlockchainService
from ..utils.decorators import admin_required
from ..utils.validators import validate_uuid

logger = logging.getLogger(__name__)

blockchain_bp = Blueprint('blockchain', __name__)


@blockchain_bp.route('/chain', methods=['GET'])
@jwt_required()
@limiter.limit("30/minute")
def get_chain():
    """Get the full blockchain with pagination."""
    try:
        page = int(request.args.get('page', 1))
        per_page = int(request.args.get('per_page', 50))
        if page < 1:
            page = 1
        if per_page < 1:
            per_page = 50
        per_page = min(per_page, 100)
    except (ValueError, TypeError):
        return jsonify({'error': 'Invalid pagination parameters'}), 400

    result = BlockchainService.get_full_chain(page, per_page)
    return jsonify(result), 200


@blockchain_bp.route('/chain/verify', methods=['GET'])
@jwt_required()
@limiter.limit("10/minute")
def verify_chain():
    """Verify the entire blockchain integrity."""
    result = BlockchainService.verify_chain()
    status_code = 200 if result['valid'] else 409
    return jsonify(result), status_code


@blockchain_bp.route('/chain/stats', methods=['GET'])
@jwt_required()
@limiter.limit("30/minute")
def chain_stats():
    """Get blockchain statistics."""
    length = BlockchainService.get_chain_length()
    latest = BlockchainService.get_latest_block()
    anchored = 0
    if length > 0:
        from ..models.blockchain import EvidenceBlock
        anchored = EvidenceBlock.query.filter(
            EvidenceBlock.tx_hash.isnot(None)
        ).count()

    return jsonify({
        'chain_length': length,
        'latest_block': latest.to_dict() if latest else None,
        'genesis_exists': length > 0,
        'anchored_to_ethereum': anchored,
    }), 200


@blockchain_bp.route('/chain/export', methods=['GET'])
@jwt_required()
@limiter.limit("5/minute")
def export_chain():
    """
    Export the full blockchain as JSON for external verification.
    Useful for court submissions and independent audits.
    """
    from datetime import datetime, timezone
    chain = BlockchainService.export_chain()
    return jsonify({
        'chain': chain,
        'total_blocks': len(chain),
        'exported_at': datetime.now(timezone.utc).isoformat(),
    }), 200


@blockchain_bp.route('/block/<int:index>', methods=['GET'])
@jwt_required()
def get_block(index):
    """Get a specific block by index."""
    block = BlockchainService.get_block_by_index(index)
    if not block:
        return jsonify({'error': 'Block not found'}), 404
    return jsonify(block.to_dict()), 200


@blockchain_bp.route('/evidence/<evidence_id>/verify', methods=['POST'])
@jwt_required()
@limiter.limit("20/minute")
def verify_evidence(evidence_id):
    """Verify evidence against blockchain record."""
    if not validate_uuid(evidence_id):
        return jsonify({'error': 'Invalid evidence ID format'}), 400

    data = request.get_json(silent=True) or {}
    current_hash = data.get('hash', '')

    if not current_hash:
        from ..models import Evidence
        evidence = db.session.get(Evidence, evidence_id)
        if not evidence:
            return jsonify({'error': 'Evidence not found'}), 404
        current_hash = evidence.sha256_hash

    result = BlockchainService.verify_evidence(evidence_id, current_hash)
    return jsonify(result), 200


@blockchain_bp.route('/incident/<incident_id>/chain', methods=['GET'])
@jwt_required()
def get_incident_chain(incident_id):
    """Get all blockchain records for an incident."""
    if not validate_uuid(incident_id):
        return jsonify({'error': 'Invalid incident ID format'}), 400

    chain = BlockchainService.get_evidence_chain(incident_id)
    return jsonify({
        'incident_id': incident_id,
        'blocks': chain,
        'count': len(chain),
    }), 200


@blockchain_bp.route('/audit-log', methods=['GET'])
@jwt_required()
@admin_required
@limiter.limit("20/minute")
def get_audit_log():
    """Get blockchain audit log (admin only)."""
    try:
        page = int(request.args.get('page', 1))
        per_page = int(request.args.get('per_page', 50))
        per_page = min(per_page, 100)
    except (ValueError, TypeError):
        return jsonify({'error': 'Invalid pagination parameters'}), 400

    result = BlockchainService.get_audit_log(page, per_page)
    return jsonify(result), 200


@blockchain_bp.route('/anchor', methods=['POST'])
@admin_required
@limiter.limit("5/minute")
def anchor_to_ethereum():
    """Anchor a block hash to Ethereum (admin only)."""
    data = request.get_json(silent=True) or {}
    block_hash = data.get('block_hash', '')

    if not block_hash:
        latest = BlockchainService.get_latest_block()
        if not latest:
            return jsonify({'error': 'No blocks to anchor'}), 404
        block_hash = latest.block_hash

    # Use Celery for async anchoring if available
    try:
        from ..services.celery_tasks import anchor_block_ethereum
        anchor_block_ethereum.delay(block_hash)
        return jsonify({
            'queued': True,
            'block_hash': block_hash,
            'message': 'Ethereum anchoring queued',
        }), 202
    except Exception:
        # Synchronous fallback
        result = BlockchainService.anchor_to_ethereum(block_hash)
        status_code = 200 if result.get('anchored') else 503
        return jsonify(result), status_code


@blockchain_bp.route('/genesis', methods=['POST'])
@admin_required
def initialize_genesis():
    """Initialize the genesis block (admin only, one-time)."""
    genesis = BlockchainService.create_genesis_block()
    return jsonify({
        'message': 'Genesis block initialized',
        'block': genesis.to_dict(),
    }), 201
