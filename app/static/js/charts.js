/**
 * RakshaCharts — Chart.js configuration module for the RAKSHA SOS Dashboard.
 */

const RakshaCharts = (() => {
  const TREND_MOCK = [3, 7, 4, 9, 6, 12, 8];
  const RESPONSE_MOCK = [3.2, 2.8, 4.1, 3.5, 2.9, 3.8, 4.2];

  let trendChartInstance = null;
  let responseChartInstance = null;

  /* ── helpers ────────────────────────────────────────────────────────────── */

  function _lastSevenDayLabels() {
    const days = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
    const labels = [];
    for (let i = 6; i >= 0; i--) {
      const d = new Date();
      d.setDate(d.getDate() - i);
      labels.push(days[d.getDay()]);
    }
    return labels;
  }

  function _buildGradient(ctx, chartArea) {
    const gradient = ctx.createLinearGradient(0, chartArea.top, 0, chartArea.bottom);
    gradient.addColorStop(0, 'rgba(6,182,212,0.3)');
    gradient.addColorStop(1, 'rgba(6,182,212,0)');
    return gradient;
  }

  const _darkTooltip = {
    backgroundColor: 'rgba(10,14,26,0.95)',
    titleColor: '#06b6d4',
    bodyColor: '#e2e8f0',
    borderColor: 'rgba(6,182,212,0.4)',
    borderWidth: 1,
    padding: 10,
    cornerRadius: 6,
  };

  const _gridColor = 'rgba(255,255,255,0.05)';

  /* ── public API ─────────────────────────────────────────────────────────── */

  /**
   * Initialise (or re-initialise) the incident trend line chart.
   * @param {string} canvasId  - ID of the <canvas> element.
   * @param {number[]} data    - Array of 7 daily incident counts.
   */
  function initTrendChart(canvasId, data = TREND_MOCK) {
    const canvas = document.getElementById(canvasId);
    if (!canvas) return null;

    if (trendChartInstance) {
      trendChartInstance.destroy();
      trendChartInstance = null;
    }

    const ctx = canvas.getContext('2d');

    trendChartInstance = new Chart(ctx, {
      type: 'line',
      data: {
        labels: _lastSevenDayLabels(),
        datasets: [{
          label: 'Incidents',
          data,
          borderColor: '#06b6d4',
          borderWidth: 2,
          pointBackgroundColor: '#06b6d4',
          pointBorderColor: '#0a0e1a',
          pointRadius: 4,
          pointHoverRadius: 6,
          tension: 0.4,
          fill: true,
          backgroundColor(context) {
            const chart = context.chart;
            const { ctx: c, chartArea } = chart;
            if (!chartArea) return 'transparent';
            return _buildGradient(c, chartArea);
          },
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: {
            ...(_darkTooltip),
            callbacks: {
              label: (item) => ` ${item.parsed.y} incidents`,
            },
          },
        },
        scales: {
          x: {
            grid: { color: _gridColor },
            ticks: { color: '#94a3b8' },
          },
          y: {
            beginAtZero: true,
            grid: { color: _gridColor },
            ticks: { color: '#94a3b8', precision: 0 },
            title: {
              display: true,
              text: 'Incidents',
              color: '#64748b',
            },
          },
        },
        layout: {
          padding: { top: 8 },
        },
        backgroundColor: '#0a0e1a',
      },
    });

    return trendChartInstance;
  }

  /**
   * Initialise (or re-initialise) the response-time bar chart.
   * @param {string} canvasId  - ID of the <canvas> element.
   * @param {number[]} data    - Array of response times in seconds.
   */
  function initResponseChart(canvasId, data = RESPONSE_MOCK) {
    const canvas = document.getElementById(canvasId);
    if (!canvas) return null;

    if (responseChartInstance) {
      responseChartInstance.destroy();
      responseChartInstance = null;
    }

    const ctx = canvas.getContext('2d');
    const labels = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

    /* Goal-line drawn as a custom plugin (no annotation plugin required) */
    const goalLinePlugin = {
      id: 'goalLine',
      afterDraw(chart) {
        const { ctx: c, chartArea, scales } = chart;
        const y = scales.y.getPixelForValue(10);
        c.save();
        c.beginPath();
        c.setLineDash([6, 4]);
        c.strokeStyle = 'rgba(239,68,68,0.8)';
        c.lineWidth = 1.5;
        c.moveTo(chartArea.left, y);
        c.lineTo(chartArea.right, y);
        c.stroke();
        c.setLineDash([]);
        c.fillStyle = 'rgba(239,68,68,0.9)';
        c.font = '11px sans-serif';
        c.fillText('Goal: 10s', chartArea.right - 58, y - 5);
        c.restore();
      },
    };

    responseChartInstance = new Chart(ctx, {
      type: 'bar',
      plugins: [goalLinePlugin],
      data: {
        labels,
        datasets: [{
          label: 'Response Time (s)',
          data,
          backgroundColor: 'rgba(139,92,246,0.7)',
          borderColor: '#8b5cf6',
          borderWidth: 1,
          borderRadius: 4,
          hoverBackgroundColor: 'rgba(139,92,246,0.9)',
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: {
            ..._darkTooltip,
            callbacks: {
              label: (item) => ` ${item.parsed.y}s response time`,
            },
          },
        },
        scales: {
          x: {
            grid: { color: _gridColor },
            ticks: { color: '#94a3b8' },
          },
          y: {
            min: 0,
            max: 15,
            grid: { color: _gridColor },
            ticks: {
              color: '#94a3b8',
              callback: (v) => `${v}s`,
            },
            title: {
              display: true,
              text: 'Seconds',
              color: '#64748b',
            },
          },
        },
        backgroundColor: '#0a0e1a',
      },
    });

    return responseChartInstance;
  }

  /**
   * Fetch new data from the API and update the trend chart.
   * @param {'24h'|'7d'|'30d'} period
   */
  async function updateTrendChart(period = '7d') {
    const data = await fetchChartData(period);
    if (!trendChartInstance || !data) return;
    trendChartInstance.data.datasets[0].data = data.counts;
    trendChartInstance.data.labels = data.labels;
    trendChartInstance.update();
  }

  /**
   * Call the dashboard stats API and return formatted chart data.
   * Falls back to mock data on error.
   * @param {'24h'|'7d'|'30d'} period
   * @returns {Promise<{labels: string[], counts: number[]}>}
   */
  async function fetchChartData(period = '7d') {
    try {
      const res = await fetch(`/api/dashboard/stats?period=${encodeURIComponent(period)}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const json = await res.json();
      return {
        labels: json.labels || _lastSevenDayLabels(),
        counts: json.counts || TREND_MOCK,
      };
    } catch (err) {
      console.warn('[RakshaCharts] fetchChartData failed, using mock data:', err);
      return { labels: _lastSevenDayLabels(), counts: TREND_MOCK };
    }
  }

  /* ── bootstrap ──────────────────────────────────────────────────────────── */

  document.addEventListener('DOMContentLoaded', () => {
    if (document.getElementById('trendChart')) {
      initTrendChart('trendChart');
    }
    if (document.getElementById('responseChart')) {
      initResponseChart('responseChart');
    }
  });

  return { initTrendChart, initResponseChart, updateTrendChart, fetchChartData };
})();

window.RakshaCharts = RakshaCharts;
