import logging
from datetime import datetime, timezone, timedelta
from ..models import Incident

logger = logging.getLogger(__name__)


def get_heatmap_data(days: int = 30) -> list:
    """
    Get anonymized heatmap data points from the last N days.
    Only returns lat/lon pairs (no PII).
    """
    window = datetime.now(timezone.utc) - timedelta(days=days)
    incidents = Incident.query.filter(
        Incident.created_at >= window,
        Incident.latitude.isnot(None),
        Incident.longitude.isnot(None),
    ).all()

    return [
        [i.latitude, i.longitude, 1.0]
        for i in incidents
        if i.latitude and i.longitude
    ]


def generate_heatmap_html(data: list) -> str:
    """Generate Folium HeatMap HTML from data points."""
    try:
        import folium
        from folium.plugins import HeatMap

        # Centre on India
        m = folium.Map(location=[20.5937, 78.9629], zoom_start=5, tiles='CartoDB positron')

        if data:
            HeatMap(data, min_opacity=0.3, radius=20, blur=15).add_to(m)

        folium.map.LayerControl().add_to(m)
        return m._repr_html_()
    except ImportError:
        logger.error("folium not installed")
        return "<p>Heatmap unavailable</p>"
