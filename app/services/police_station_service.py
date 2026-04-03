"""
Police Station Location Service.
Uses Google Places API to find nearest police stations for incident response.
"""
import logging
import requests
from flask import current_app
from ..utils.retry import retry_with_backoff, CircuitBreakerOpenError

logger = logging.getLogger(__name__)

# Fallback police stations for demo/development (major cities)
_DEMO_POLICE_STATIONS = {
    'MH': [
        {'name': 'Andheri Police Station', 'address': 'Andheri West, Mumbai', 'lat': 19.1197, 'lng': 72.8464, 'phone': '022-26281111'},
        {'name': 'Bandra Police Station', 'address': 'Bandra West, Mumbai', 'lat': 19.0596, 'lng': 72.8295, 'phone': '022-26515757'},
        {'name': 'Dadar Police Station', 'address': 'Dadar East, Mumbai', 'lat': 19.0178, 'lng': 72.8478, 'phone': '022-24137800'},
    ],
    'DL': [
        {'name': 'Connaught Place Police Station', 'address': 'CP, New Delhi', 'lat': 28.6315, 'lng': 77.2167, 'phone': '011-23413570'},
        {'name': 'Saket Police Station', 'address': 'Saket, New Delhi', 'lat': 28.5244, 'lng': 77.2090, 'phone': '011-26964700'},
    ],
    'KA': [
        {'name': 'Cubbon Park Police Station', 'address': 'MG Road, Bangalore', 'lat': 12.9756, 'lng': 77.6099, 'phone': '080-22942222'},
        {'name': 'Whitefield Police Station', 'address': 'Whitefield, Bangalore', 'lat': 12.9698, 'lng': 77.7500, 'phone': '080-28452100'},
    ],
    'TN': [
        {'name': 'T Nagar Police Station', 'address': 'T Nagar, Chennai', 'lat': 13.0418, 'lng': 80.2341, 'phone': '044-24341234'},
    ],
}


def _haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate distance between two points in km using Haversine formula."""
    import math
    R = 6371  # Earth radius in km
    
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)
    delta_lat = math.radians(lat2 - lat1)
    delta_lon = math.radians(lon2 - lon1)
    
    a = (math.sin(delta_lat / 2) ** 2 +
         math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lon / 2) ** 2)
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    
    return R * c


@retry_with_backoff(
    max_retries=2,
    base_delay=0.5,
    max_delay=3.0,
    exceptions=(requests.RequestException, requests.Timeout),
    circuit_breaker_name='google_places',
)
def _search_google_places(latitude: float, longitude: float, api_key: str, radius_m: int = 5000) -> list:
    """
    Search for nearby police stations using Google Places API.
    Returns list of police station dictionaries.
    """
    url = 'https://maps.googleapis.com/maps/api/place/nearbysearch/json'
    params = {
        'location': f'{latitude},{longitude}',
        'radius': radius_m,
        'type': 'police',
        'key': api_key,
    }
    
    resp = requests.get(url, params=params, timeout=10)
    resp.raise_for_status()
    data = resp.json()
    
    if data.get('status') != 'OK':
        logger.warning(f"Google Places API returned status: {data.get('status')}")
        return []
    
    stations = []
    for place in data.get('results', [])[:10]:  # Limit to 10 results
        location = place.get('geometry', {}).get('location', {})
        station = {
            'place_id': place.get('place_id'),
            'name': place.get('name'),
            'address': place.get('vicinity'),
            'lat': location.get('lat'),
            'lng': location.get('lng'),
            'rating': place.get('rating'),
            'open_now': place.get('opening_hours', {}).get('open_now'),
            'distance_km': _haversine_distance(
                latitude, longitude,
                location.get('lat', 0), location.get('lng', 0)
            ) if location.get('lat') else None,
        }
        stations.append(station)
    
    # Sort by distance
    stations.sort(key=lambda x: x.get('distance_km') or float('inf'))
    return stations


@retry_with_backoff(
    max_retries=1,
    base_delay=0.5,
    exceptions=(requests.RequestException,),
    circuit_breaker_name='google_places_details',
)
def _get_place_details(place_id: str, api_key: str) -> dict:
    """Get detailed information about a place including phone number."""
    url = 'https://maps.googleapis.com/maps/api/place/details/json'
    params = {
        'place_id': place_id,
        'fields': 'name,formatted_address,formatted_phone_number,international_phone_number,geometry,opening_hours,website',
        'key': api_key,
    }
    
    resp = requests.get(url, params=params, timeout=10)
    resp.raise_for_status()
    data = resp.json()
    
    if data.get('status') != 'OK':
        return {}
    
    result = data.get('result', {})
    location = result.get('geometry', {}).get('location', {})
    
    return {
        'place_id': place_id,
        'name': result.get('name'),
        'address': result.get('formatted_address'),
        'phone': result.get('formatted_phone_number'),
        'international_phone': result.get('international_phone_number'),
        'lat': location.get('lat'),
        'lng': location.get('lng'),
        'website': result.get('website'),
        'opening_hours': result.get('opening_hours', {}).get('weekday_text'),
    }


def find_nearest_police_stations(
    latitude: float,
    longitude: float,
    radius_m: int = 5000,
    limit: int = 5,
    include_details: bool = False,
) -> dict:
    """
    Find nearest police stations to given coordinates.
    
    Args:
        latitude: Incident latitude
        longitude: Incident longitude
        radius_m: Search radius in meters (default 5km)
        limit: Maximum number of stations to return
        include_details: If True, fetch detailed info (phone, hours) for each station
    
    Returns:
        {
            'success': bool,
            'stations': [...],
            'source': 'google_places' | 'demo_fallback',
            'incident_location': {'lat': ..., 'lng': ...},
        }
    """
    if latitude is None or longitude is None:
        return {
            'success': False,
            'error': 'Invalid coordinates',
            'stations': [],
        }
    
    # Try Google Places API first
    api_key = current_app.config.get('GOOGLE_PLACES_API_KEY', '')
    
    if api_key:
        try:
            stations = _search_google_places(latitude, longitude, api_key, radius_m)
            
            if stations:
                # Optionally fetch details for each station
                if include_details:
                    for station in stations[:limit]:
                        if station.get('place_id'):
                            try:
                                details = _get_place_details(station['place_id'], api_key)
                                station.update({
                                    'phone': details.get('phone'),
                                    'international_phone': details.get('international_phone'),
                                    'website': details.get('website'),
                                    'opening_hours': details.get('opening_hours'),
                                })
                            except Exception as e:
                                logger.debug(f"Failed to get place details: {e}")
                
                return {
                    'success': True,
                    'stations': stations[:limit],
                    'source': 'google_places',
                    'incident_location': {'lat': latitude, 'lng': longitude},
                    'search_radius_m': radius_m,
                }
        except CircuitBreakerOpenError:
            logger.warning("Google Places circuit breaker open - using fallback")
        except Exception as e:
            logger.warning(f"Google Places API failed: {e}")
    
    # Fallback to demo data
    return _find_demo_stations(latitude, longitude, limit)


def _find_demo_stations(latitude: float, longitude: float, limit: int = 5) -> dict:
    """Fallback: find stations from demo data based on coordinates."""
    all_stations = []
    
    for state_code, stations in _DEMO_POLICE_STATIONS.items():
        for station in stations:
            distance = _haversine_distance(
                latitude, longitude,
                station['lat'], station['lng']
            )
            all_stations.append({
                **station,
                'distance_km': round(distance, 2),
                'source': 'demo_fallback',
            })
    
    # Sort by distance and limit
    all_stations.sort(key=lambda x: x['distance_km'])
    
    return {
        'success': True,
        'stations': all_stations[:limit],
        'source': 'demo_fallback',
        'incident_location': {'lat': latitude, 'lng': longitude},
        'note': 'Using demo data - configure GOOGLE_PLACES_API_KEY for production',
    }


def assign_nearest_station_to_incident(incident_id: str) -> dict:
    """
    Automatically assign the nearest police station to an incident.
    Updates incident extra_data with assigned station info.
    """
    from ..extensions import db
    from ..models import Incident
    
    incident = db.session.get(Incident, incident_id)
    if not incident:
        return {'success': False, 'error': 'Incident not found'}
    
    if incident.latitude is None or incident.longitude is None:
        return {'success': False, 'error': 'Incident has no coordinates'}
    
    result = find_nearest_police_stations(
        incident.latitude,
        incident.longitude,
        limit=1,
        include_details=True,
    )
    
    if not result.get('success') or not result.get('stations'):
        return {'success': False, 'error': 'No police stations found nearby'}
    
    nearest = result['stations'][0]
    
    # Update incident with assigned station
    extra = incident.extra_data or {}
    extra['assigned_police_station'] = {
        'name': nearest.get('name'),
        'address': nearest.get('address'),
        'phone': nearest.get('phone'),
        'distance_km': nearest.get('distance_km'),
        'lat': nearest.get('lat'),
        'lng': nearest.get('lng'),
        'assigned_at': __import__('datetime').datetime.now(
            __import__('datetime').timezone.utc
        ).isoformat(),
    }
    incident.extra_data = extra
    db.session.commit()
    
    logger.info(f"Assigned police station '{nearest.get('name')}' to incident {incident_id}")
    
    return {
        'success': True,
        'incident_id': incident_id,
        'assigned_station': extra['assigned_police_station'],
    }
