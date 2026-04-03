"""
Location service: resolves cell tower IDs to geographic coordinates.

Production providers:
  1. OpenCelliD API (primary) - global cell tower database
  2. Google Geolocation API (fallback)
  3. Hardcoded demo map (dev fallback)
"""
import logging
import requests
from flask import current_app
from ..utils.retry import retry_with_backoff, CircuitBreakerOpenError

logger = logging.getLogger(__name__)

# Demo cell tower map for development/testing
_TOWER_MAP = {
    'MH_001': {'zone': 'Andheri, Mumbai', 'latitude': 19.1136, 'longitude': 72.8697},
    'MH_002': {'zone': 'Dadar, Mumbai', 'latitude': 19.0178, 'longitude': 72.8478},
    'MH_003': {'zone': 'Pune Station, Pune', 'latitude': 18.5285, 'longitude': 73.8741},
    'DL_001': {'zone': 'Connaught Place, Delhi', 'latitude': 28.6315, 'longitude': 77.2167},
    'DL_002': {'zone': 'Saket, Delhi', 'latitude': 28.5244, 'longitude': 77.2167},
    'KA_001': {'zone': 'MG Road, Bangalore', 'latitude': 12.9756, 'longitude': 77.6099},
    'KA_002': {'zone': 'Whitefield, Bangalore', 'latitude': 12.9698, 'longitude': 77.7500},
    'TN_001': {'zone': 'T. Nagar, Chennai', 'latitude': 13.0418, 'longitude': 80.2341},
    'TN_002': {'zone': 'Adyar, Chennai', 'latitude': 13.0012, 'longitude': 80.2565},
    'WB_001': {'zone': 'Park Street, Kolkata', 'latitude': 22.5546, 'longitude': 88.3522},
    'GJ_001': {'zone': 'SG Highway, Ahmedabad', 'latitude': 23.0225, 'longitude': 72.5714},
    'RJ_001': {'zone': 'MI Road, Jaipur', 'latitude': 26.9124, 'longitude': 75.7873},
    'UP_001': {'zone': 'Hazratganj, Lucknow', 'latitude': 26.8467, 'longitude': 80.9462},
    'AP_001': {'zone': 'Jubilee Hills, Hyderabad', 'latitude': 17.4326, 'longitude': 78.4071},
    'TS_001': {'zone': 'Hitech City, Hyderabad', 'latitude': 17.4435, 'longitude': 78.3772},
    'KL_001': {'zone': 'MG Road, Kochi', 'latitude': 9.9712, 'longitude': 76.2794},
    'MP_001': {'zone': 'New Market, Bhopal', 'latitude': 23.2599, 'longitude': 77.4126},
}

_STATE_CENTERS = {
    'MH': {'zone': 'Maharashtra', 'latitude': 19.7515, 'longitude': 75.7139},
    'DL': {'zone': 'Delhi', 'latitude': 28.7041, 'longitude': 77.1025},
    'KA': {'zone': 'Karnataka', 'latitude': 15.3173, 'longitude': 75.7139},
    'TN': {'zone': 'Tamil Nadu', 'latitude': 11.1271, 'longitude': 78.6569},
    'WB': {'zone': 'West Bengal', 'latitude': 22.9868, 'longitude': 87.8550},
    'GJ': {'zone': 'Gujarat', 'latitude': 22.2587, 'longitude': 71.1924},
    'RJ': {'zone': 'Rajasthan', 'latitude': 27.0238, 'longitude': 74.2179},
    'UP': {'zone': 'Uttar Pradesh', 'latitude': 26.8467, 'longitude': 80.9462},
    'AP': {'zone': 'Andhra Pradesh', 'latitude': 15.9129, 'longitude': 79.7400},
    'TS': {'zone': 'Telangana', 'latitude': 18.1124, 'longitude': 79.0193},
    'KL': {'zone': 'Kerala', 'latitude': 10.8505, 'longitude': 76.2711},
    'MP': {'zone': 'Madhya Pradesh', 'latitude': 22.9734, 'longitude': 78.6569},
    'BR': {'zone': 'Bihar', 'latitude': 25.0961, 'longitude': 85.3131},
    'OR': {'zone': 'Odisha', 'latitude': 20.9517, 'longitude': 85.0985},
    'AS': {'zone': 'Assam', 'latitude': 26.2006, 'longitude': 92.9376},
    'PB': {'zone': 'Punjab', 'latitude': 31.1471, 'longitude': 75.3412},
    'HR': {'zone': 'Haryana', 'latitude': 29.0588, 'longitude': 76.0856},
}

_DEFAULT_LOCATION = {'zone': 'Unknown Area', 'latitude': None, 'longitude': None}


def get_location_from_tower(cell_tower_id: str) -> dict:
    """
    Resolve cell tower ID to approximate location.
    Tries: 1) OpenCelliD API  2) Google Geolocation  3) Local demo map.
    """
    if not cell_tower_id:
        return _DEFAULT_LOCATION

    # Try OpenCelliD API (production)
    opencellid_key = current_app.config.get('OPENCELLID_API_KEY', '') if current_app else ''
    if opencellid_key:
        try:
            result = _lookup_opencellid(cell_tower_id, opencellid_key)
            if result:
                return result
        except (CircuitBreakerOpenError, Exception) as e:
            logger.warning(f"OpenCelliD lookup failed: {e}")

    # Try Google Geolocation API (fallback)
    google_key = current_app.config.get('GOOGLE_GEOLOCATION_API_KEY', '') if current_app else ''
    if google_key:
        try:
            result = _lookup_google_geolocation(cell_tower_id, google_key)
            if result:
                return result
        except (CircuitBreakerOpenError, Exception) as e:
            logger.warning(f"Google Geolocation lookup failed: {e}")

    # Demo map fallback
    return _lookup_demo_map(cell_tower_id)


@retry_with_backoff(
    max_retries=1, base_delay=0.3,
    exceptions=(requests.RequestException,),
    circuit_breaker_name='opencellid',
)
def _lookup_opencellid(cell_tower_id: str, api_key: str) -> dict | None:
    """
    Query OpenCelliD API for cell tower location.
    Expected cell_tower_id format: MCC-MNC-LAC-CID (e.g., 404-10-1234-5678)
    """
    parts = cell_tower_id.split('-')
    if len(parts) != 4:
        return None

    mcc, mnc, lac, cid = parts
    resp = requests.get(
        'https://opencellid.org/cell/get',
        params={
            'key': api_key,
            'mcc': mcc,
            'mnc': mnc,
            'lac': lac,
            'cellid': cid,
            'format': 'json',
        },
        timeout=5,
    )

    if resp.status_code == 200:
        data = resp.json()
        if data.get('lat') and data.get('lon'):
            return {
                'zone': f"Cell {cell_tower_id}",
                'latitude': float(data['lat']),
                'longitude': float(data['lon']),
                'accuracy_m': data.get('range', 1000),
                'source': 'opencellid',
            }
    return None


@retry_with_backoff(
    max_retries=1, base_delay=0.3,
    exceptions=(requests.RequestException,),
    circuit_breaker_name='google_geo',
)
def _lookup_google_geolocation(cell_tower_id: str, api_key: str) -> dict | None:
    """
    Query Google Geolocation API for cell tower location.
    Expected cell_tower_id format: MCC-MNC-LAC-CID
    """
    parts = cell_tower_id.split('-')
    if len(parts) != 4:
        return None

    mcc, mnc, lac, cid = parts
    try:
        cell_payload = {
            'mobileCountryCode': int(mcc),
            'mobileNetworkCode': int(mnc),
            'locationAreaCode': int(lac),
            'cellId': int(cid),
        }
    except (ValueError, TypeError):
        logger.warning(f"Invalid cell tower ID format: {cell_tower_id}")
        return None

    resp = requests.post(
        f'https://www.googleapis.com/geolocation/v1/geolocate?key={api_key}',
        json={'cellTowers': [cell_payload]},
        timeout=5,
    )

    if resp.status_code == 200:
        data = resp.json()
        location = data.get('location', {})
        if location.get('lat') and location.get('lng'):
            return {
                'zone': f"Cell {cell_tower_id}",
                'latitude': location['lat'],
                'longitude': location['lng'],
                'accuracy_m': data.get('accuracy', 1000),
                'source': 'google',
            }
    return None


def _lookup_demo_map(cell_tower_id: str) -> dict:
    """Fallback: resolve from hardcoded demo tower map."""
    location = _TOWER_MAP.get(cell_tower_id.upper())
    if location:
        logger.debug(f"Cell tower {cell_tower_id} resolved via demo map -> {location['zone']}")
        return {**location, 'source': 'demo_map'}

    # Attempt state prefix match (e.g., MH_ -> Maharashtra)
    prefix = cell_tower_id[:2].upper() if len(cell_tower_id) >= 2 else ''
    state = _STATE_CENTERS.get(prefix)
    if state:
        return {**state, 'source': 'state_prefix'}

    return _DEFAULT_LOCATION


def reverse_geocode(latitude: float, longitude: float) -> str:
    """
    Reverse geocode lat/lon to human-readable address.
    Uses Nominatim (OpenStreetMap) - free, no API key needed.
    """
    if latitude is None or longitude is None:
        return 'Unknown location'

    try:
        resp = requests.get(
            'https://nominatim.openstreetmap.org/reverse',
            params={
                'lat': latitude,
                'lon': longitude,
                'format': 'json',
                'zoom': 16,
            },
            headers={'User-Agent': 'RAKSHA-SOS/2.1'},
            timeout=5,
        )
        if resp.status_code == 200:
            data = resp.json()
            return data.get('display_name', f'{latitude:.4f}, {longitude:.4f}')
    except Exception as e:
        logger.warning(f"Reverse geocoding failed: {e}")

    return f'{latitude:.4f}, {longitude:.4f}'
