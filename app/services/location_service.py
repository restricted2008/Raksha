import logging

logger = logging.getLogger(__name__)

# Stub cell tower to location mapping (production: use real TRAI/OpenCelliD API)
_TOWER_MAP = {
    'MH_001': {'zone': 'Andheri, Mumbai', 'latitude': 19.1136, 'longitude': 72.8697},
    'DL_001': {'zone': 'Connaught Place, Delhi', 'latitude': 28.6315, 'longitude': 77.2167},
    'KA_001': {'zone': 'MG Road, Bangalore', 'latitude': 12.9756, 'longitude': 77.6099},
    'TN_001': {'zone': 'T. Nagar, Chennai', 'latitude': 13.0418, 'longitude': 80.2341},
    'WB_001': {'zone': 'Park Street, Kolkata', 'latitude': 22.5546, 'longitude': 88.3522},
}

_DEFAULT_LOCATION = {'zone': 'Unknown Area', 'latitude': None, 'longitude': None}


def get_location_from_tower(cell_tower_id: str) -> dict:
    """
    Resolve cell tower ID to approximate location.
    In production, integrate with TRAI MNPPC or OpenCelliD API.
    """
    if not cell_tower_id:
        return _DEFAULT_LOCATION

    location = _TOWER_MAP.get(cell_tower_id.upper())
    if location:
        logger.debug(f"Cell tower {cell_tower_id} resolved to {location['zone']}")
        return location

    # Attempt prefix match (e.g., MH_ -> Maharashtra)
    prefix = cell_tower_id[:2].upper() if len(cell_tower_id) >= 2 else ''
    state_map = {
        'MH': 'Maharashtra', 'DL': 'Delhi', 'KA': 'Karnataka',
        'TN': 'Tamil Nadu', 'WB': 'West Bengal', 'GJ': 'Gujarat',
        'RJ': 'Rajasthan', 'UP': 'Uttar Pradesh', 'AP': 'Andhra Pradesh',
        'TS': 'Telangana', 'KL': 'Kerala', 'MP': 'Madhya Pradesh',
    }
    state = state_map.get(prefix)
    if state:
        return {'zone': state, 'latitude': None, 'longitude': None}

    return _DEFAULT_LOCATION
