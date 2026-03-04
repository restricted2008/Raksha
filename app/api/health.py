from flask import Blueprint, jsonify
from ..extensions import db

health_bp = Blueprint('health', __name__)


@health_bp.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint."""
    try:
        db.session.execute(db.text('SELECT 1'))
        db_status = 'ok'
    except Exception:
        db_status = 'error'

    # Check blockchain
    try:
        from ..services.blockchain_service import BlockchainService
        chain_len = BlockchainService.get_chain_length()
        blockchain_status = 'ok' if chain_len >= 0 else 'error'
    except Exception:
        blockchain_status = 'unavailable'
        chain_len = 0

    # Check Redis
    try:
        from flask import current_app
        import redis
        redis_url = current_app.config.get('REDIS_URL', 'redis://localhost:6379/0')
        r = redis.from_url(redis_url, socket_timeout=2)
        r.ping()
        redis_status = 'ok'
    except Exception:
        redis_status = 'unavailable'

    overall = 'ok' if db_status == 'ok' else 'degraded'

    return jsonify({
        'status': overall,
        'database': db_status,
        'blockchain': blockchain_status,
        'blockchain_blocks': chain_len,
        'redis': redis_status,
        'version': '2.0.0',
    }), 200
