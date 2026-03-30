"""Tests for enhanced location service."""
import pytest
from app.services.location_service import get_location_from_tower, _lookup_demo_map, reverse_geocode


class TestLocationService:
    """Test location resolution from cell tower ID."""

    def test_known_tower(self, app):
        with app.app_context():
            loc = get_location_from_tower('MH_001')
            assert loc['zone'] == 'Andheri, Mumbai'
            assert abs(loc['latitude'] - 19.1136) < 0.01
            assert abs(loc['longitude'] - 72.8697) < 0.01

    def test_state_prefix_fallback(self, app):
        with app.app_context():
            loc = get_location_from_tower('MH_999')  # Unknown tower, but MH prefix
            assert 'Maharashtra' in loc['zone']

    def test_unknown_tower(self, app):
        with app.app_context():
            loc = get_location_from_tower('XX_999')
            assert loc['zone'] == 'Unknown Area'
            assert loc['latitude'] is None

    def test_empty_tower_id(self, app):
        with app.app_context():
            loc = get_location_from_tower('')
            assert loc['zone'] == 'Unknown Area'

    def test_none_tower_id(self, app):
        with app.app_context():
            loc = get_location_from_tower(None)
            assert loc['zone'] == 'Unknown Area'

    def test_all_demo_towers_have_coordinates(self):
        """Every tower in demo map should have lat/lon."""
        from app.services.location_service import _TOWER_MAP
        for tower_id, loc in _TOWER_MAP.items():
            assert loc['latitude'] is not None, f"{tower_id} missing latitude"
            assert loc['longitude'] is not None, f"{tower_id} missing longitude"
            assert loc['zone'], f"{tower_id} missing zone"

    def test_case_insensitive_lookup(self, app):
        with app.app_context():
            loc = get_location_from_tower('mh_001')
            assert 'Mumbai' in loc['zone'] or 'Maharashtra' in loc['zone']


class TestDemoMapLookup:
    """Test the demo map fallback directly."""

    def test_delhi_tower(self):
        loc = _lookup_demo_map('DL_001')
        assert 'Delhi' in loc['zone']
        assert loc['source'] == 'demo_map'

    def test_state_prefix_match(self):
        loc = _lookup_demo_map('GJ_999')
        assert loc['zone'] == 'Gujarat'
        assert loc['source'] == 'state_prefix'
