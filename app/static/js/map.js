/**
 * RakshaMap — Leaflet map initialisation module for the RAKSHA SOS Dashboard.
 */

const RakshaMap = (() => {
  const DARK_TILES = 'https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png';
  const TILE_ATTR = '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors &copy; <a href="https://carto.com/">CARTO</a>';

  const INDIA_CENTER = [20.5937, 78.9629];

  const DEMO_POINTS = [
    { lat: 28.6,  lng: 77.2, city: 'Delhi' },
    { lat: 19.0,  lng: 72.8, city: 'Mumbai' },
    { lat: 12.9,  lng: 77.6, city: 'Bangalore' },
    { lat: 13.1,  lng: 80.3, city: 'Chennai' },
    { lat: 22.6,  lng: 88.4, city: 'Kolkata' },
  ];

  /* internal state */
  let miniMapInstance   = null;
  let fullMapInstance   = null;
  const _markerLayers   = { mini: [], full: [] };

  /* ── tile layer helper ─────────────────────────────────────────────────── */

  function _tileLayer() {
    return L.tileLayer(DARK_TILES, {
      attribution: TILE_ATTR,
      subdomains: 'abcd',
      maxZoom: 19,
    });
  }

  /* ── pulsing SOS marker ────────────────────────────────────────────────── */

  function _pulsingIcon() {
    return L.divIcon({
      className: '',
      html: `<span style="
        display:block;
        width:14px;height:14px;
        background:rgba(239,68,68,0.9);
        border:2px solid #ef4444;
        border-radius:50%;
        box-shadow:0 0 0 0 rgba(239,68,68,0.7);
        animation:raksha-pulse 1.8s infinite;
      "></span>`,
      iconSize: [14, 14],
      iconAnchor: [7, 7],
    });
  }

  /* inject pulse keyframes once */
  function _injectPulseStyle() {
    if (document.getElementById('raksha-pulse-style')) return;
    const style = document.createElement('style');
    style.id = 'raksha-pulse-style';
    style.textContent = `
      @keyframes raksha-pulse {
        0%   { box-shadow: 0 0 0 0   rgba(239,68,68,0.7); }
        70%  { box-shadow: 0 0 0 10px rgba(239,68,68,0);   }
        100% { box-shadow: 0 0 0 0   rgba(239,68,68,0);    }
      }
    `;
    document.head.appendChild(style);
  }

  /* ── public API ────────────────────────────────────────────────────────── */

  /**
   * Initialise the small dashboard map.
   * @param {string} containerId  - ID of the map container element.
   * @returns {L.Map}
   */
  function initMiniMap(containerId) {
    const el = document.getElementById(containerId);
    if (!el) return null;
    if (miniMapInstance) { miniMapInstance.remove(); miniMapInstance = null; }

    _injectPulseStyle();

    miniMapInstance = L.map(containerId, {
      scrollWheelZoom: false,
      zoomControl: true,
      attributionControl: false,
    }).setView(INDIA_CENTER, 5);

    _tileLayer().addTo(miniMapInstance);

    DEMO_POINTS.forEach(({ lat, lng, city }) => {
      addSOSMarker(lat, lng, { city, map: miniMapInstance, layer: 'mini' });
    });

    return miniMapInstance;
  }

  /**
   * Initialise the full heatmap-page map.
   * @param {string} containerId
   * @returns {L.Map}
   */
  function initFullMap(containerId) {
    const el = document.getElementById(containerId);
    if (!el) return null;
    if (fullMapInstance) { fullMapInstance.remove(); fullMapInstance = null; }

    _injectPulseStyle();

    fullMapInstance = L.map(containerId, {
      scrollWheelZoom: true,
      zoomControl: true,
      minZoom: 5,
    }).setView(INDIA_CENTER, 6);

    _tileLayer().addTo(fullMapInstance);

    DEMO_POINTS.forEach(({ lat, lng, city }) => {
      addSOSMarker(lat, lng, { city, map: fullMapInstance, layer: 'full' });
    });

    window.heatLayer = null; // placeholder; call addHeatmapLayer() to populate

    return fullMapInstance;
  }

  /**
   * Add a pulsing red SOS marker to a map.
   * @param {number} lat
   * @param {number} lng
   * @param {{ city?: string, map?: L.Map, layer?: 'mini'|'full' }} info
   * @returns {L.Marker}
   */
  function addSOSMarker(lat, lng, info = {}) {
    const targetMap = info.map || miniMapInstance || fullMapInstance;
    if (!targetMap) return null;

    const marker = L.marker([lat, lng], { icon: _pulsingIcon() });
    if (info.city) {
      marker.bindTooltip(
        `<strong style="color:#ef4444">🚨 SOS</strong><br>${info.city}`,
        { className: 'raksha-tooltip', direction: 'top' }
      );
    }
    marker.addTo(targetMap);

    const layerKey = info.layer || 'mini';
    _markerLayers[layerKey] = _markerLayers[layerKey] || [];
    _markerLayers[layerKey].push(marker);

    return marker;
  }

  /**
   * Add a Leaflet.heat heatmap layer to the full map.
   * Requires leaflet.heat to be loaded.
   * @param {Array<[number, number, number?]>} points  - [lat, lng, intensity?]
   */
  function addHeatmapLayer(points) {
    const targetMap = fullMapInstance;
    if (!targetMap) return;
    if (typeof L.heatLayer !== 'function') {
      console.warn('[RakshaMap] leaflet.heat not loaded — skipping heatmap layer.');
      return;
    }
    if (window.heatLayer) {
      targetMap.removeLayer(window.heatLayer);
    }
    window.heatLayer = L.heatLayer(points, {
      radius: 25,
      blur: 15,
      maxZoom: 10,
      gradient: { 0.2: '#06b6d4', 0.5: '#8b5cf6', 1.0: '#ef4444' },
    }).addTo(targetMap);
  }

  /**
   * Add circle markers for a cluster-style view.
   * @param {Array<{lat: number, lng: number, count?: number}>} points
   */
  function addClusterMarkers(points) {
    const targetMap = fullMapInstance || miniMapInstance;
    if (!targetMap) return;
    points.forEach(({ lat, lng, count = 1 }) => {
      L.circleMarker([lat, lng], {
        radius: Math.min(6 + count * 2, 20),
        color: '#ef4444',
        fillColor: 'rgba(239,68,68,0.5)',
        fillOpacity: 0.7,
        weight: 1,
      }).addTo(targetMap);
    });
  }

  /**
   * Clear existing markers and re-add from incident data.
   * @param {Array<{latitude: number, longitude: number, id?: string|number}>} incidents
   * @param {'mini'|'full'} layer
   */
  function updateMarkers(incidents, layer = 'full') {
    const targetMap = layer === 'mini' ? miniMapInstance : fullMapInstance;
    if (!targetMap) return;

    (_markerLayers[layer] || []).forEach((m) => targetMap.removeLayer(m));
    _markerLayers[layer] = [];

    incidents.forEach(({ latitude, longitude, id }) => {
      addSOSMarker(latitude, longitude, {
        city: id ? `Incident #${id}` : undefined,
        map: targetMap,
        layer,
      });
    });
  }

  /* ── bootstrap ─────────────────────────────────────────────────────────── */

  document.addEventListener('DOMContentLoaded', () => {
    if (document.getElementById('miniMap')) initMiniMap('miniMap');
    if (document.getElementById('fullMap'))  initFullMap('fullMap');
  });

  return {
    initMiniMap,
    initFullMap,
    addSOSMarker,
    addHeatmapLayer,
    addClusterMarkers,
    updateMarkers,
    get miniMap() { return miniMapInstance; },
    get fullMap()  { return fullMapInstance; },
  };
})();

window.RakshaMap = RakshaMap;
