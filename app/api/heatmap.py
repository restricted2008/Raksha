import logging
from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required
from ..extensions import limiter
from ..services.heatmap_service import get_heatmap_data, generate_heatmap_html

logger = logging.getLogger(__name__)

heatmap_bp = Blueprint('heatmap', __name__)


@heatmap_bp.route('/data', methods=['GET'])
@jwt_required()
@limiter.limit("30/minute")
def get_heatmap_data_endpoint():
    """Get anonymized heatmap data (authenticated only)."""
    try:
        data = get_heatmap_data(days=30)
        return jsonify({'data': data, 'count': len(data)}), 200
    except Exception as e:
        logger.error(f"Heatmap data error: {e}")
        return jsonify({'error': 'Failed to get heatmap data'}), 500


@heatmap_bp.route('/generate', methods=['GET'])
@jwt_required()
@limiter.limit("10/minute")
def generate_heatmap():
    """Generate and return Folium heatmap HTML (authenticated only)."""
    try:
        data = get_heatmap_data(days=30)
        html = generate_heatmap_html(data)
        return html, 200, {'Content-Type': 'text/html'}
    except Exception as e:
        logger.error(f"Heatmap generation error: {e}")
        return jsonify({'error': 'Failed to generate heatmap'}), 500
