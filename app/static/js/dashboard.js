// RAKSHA Dashboard - Complete JS Implementation
class RakshaDashboard {
    constructor() {
        this.API_BASE = '/api';
        this.incidents = [];
        this.prefs = {};
        this.refreshInterval = null;
        this.clockInterval = null;
        this.lastActiveSosCount = 0;
        this.audioCtx = null;
        this.charts = {};
    }

    // ── Core ────────────────────────────────────────────────────────────────

    init() {
        this.loadPrefs();
        this.initSidebar();
        this.initClock();
        this.initSearch();
        this.initSoundAlert();
        this.initPage();
        this.startAutoRefresh();
    }

    async apiFetch(path, opts = {}) {
        const token = localStorage.getItem('raksha_token');
        try {
            const res = await fetch(this.API_BASE + path, {
                ...opts,
                headers: {
                    'Authorization': 'Bearer ' + (token || ''),
                    'Content-Type': 'application/json',
                    ...(opts.headers || {})
                }
            });
            if (res.status === 401) {
                window.location.href = '/login';
                return null;
            }
            if (!res.ok) {
                this.showToast(`API error: ${res.status} ${res.statusText}`, 'error');
                return null;
            }
            return await res.json();
        } catch (err) {
            this.showToast('Network error – check your connection.', 'error');
            return null;
        }
    }

    // ── Stats ───────────────────────────────────────────────────────────────

    async loadStats() {
        const data = await this.apiFetch('/dashboard/stats');
        if (!data) return;

        const fields = {
            'stat-active':    data.active_incidents    ?? 0,
            'stat-resolved':  data.resolved_incidents  ?? 0,
            'stat-total':     data.total_incidents     ?? 0,
            'stat-users':     data.total_users         ?? 0,
            'stat-flags':     data.pending_abuse_flags ?? 0,
            'stat-blocks':    data.blockchain_blocks   ?? 0
        };

        for (const [id, value] of Object.entries(fields)) {
            const el = document.getElementById(id);
            if (el) this.animateCount(el, Number(value));
        }

        this.updateAlertBanner(data.active_incidents ?? 0, this.incidents);

        // Sound alert on new active SOS
        if (
            this.prefs.sound !== false &&
            (data.active_incidents ?? 0) > this.lastActiveSosCount
        ) {
            this.playBeep();
        }
        this.lastActiveSosCount = data.active_incidents ?? 0;
    }

    animateCount(element, target) {
        const start = parseInt(element.textContent, 10) || 0;
        const duration = 1000;
        const startTime = performance.now();

        const step = (now) => {
            const elapsed = now - startTime;
            const progress = Math.min(elapsed / duration, 1);
            const eased = 1 - Math.pow(1 - progress, 3); // ease-out cubic
            element.textContent = Math.round(start + (target - start) * eased);
            if (progress < 1) requestAnimationFrame(step);
        };

        requestAnimationFrame(step);
    }

    // ── Incidents ───────────────────────────────────────────────────────────

    async loadIncidents() {
        const data = await this.apiFetch('/dashboard/incidents?per_page=20');
        if (!data) return;
        this.incidents = data.items || [];
        this.renderIncidentsTable(this.incidents);
        this.updateAlertBanner(this.lastActiveSosCount, this.incidents);
    }

    renderIncidentsTable(items) {
        const tbody = document.getElementById('incidents-table');
        if (!tbody) return;

        if (!items || items.length === 0) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="6" class="text-center py-6 text-gray-400">
                        <div class="flex flex-col items-center gap-2">
                            <svg class="w-8 h-8 opacity-40" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                                    d="M9 12h6m-3-3v6m-7 4h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z"/>
                            </svg>
                            <span>No incidents found</span>
                        </div>
                    </td>
                </tr>`;
            return;
        }

        tbody.innerHTML = items.map(i => {
            const badgeClass = this._statusBadgeClass(i.status);
            const timeAgo = this.formatTimeAgo(i.created_at);
            return `
                <tr class="incident-row cursor-pointer hover:bg-gray-700 transition-colors duration-150"
                    data-id="${this._escAttr(i.id)}"
                    data-search="${this._escAttr([i.id, i.source_phone, i.location_zone, i.trigger_type, i.status].join(' ').toLowerCase())}">
                    <td class="px-4 py-2 font-mono text-xs text-gray-300">${this._escHtml(i.id.substring(0, 8))}</td>
                    <td class="px-4 py-2 text-sm text-gray-400" title="${this._escAttr(i.created_at)}">${timeAgo}</td>
                    <td class="px-4 py-2 text-sm">${this._escHtml(i.source_phone || '—')}</td>
                    <td class="px-4 py-2 text-sm">${this._escHtml(i.location_zone || 'Unknown')}</td>
                    <td class="px-4 py-2">
                        <span class="badge badge-trigger text-xs">${this._escHtml(i.trigger_type || '—')}</span>
                    </td>
                    <td class="px-4 py-2">
                        <span class="badge ${badgeClass}">${this._escHtml(i.status)}</span>
                    </td>
                </tr>`;
        }).join('');

        // Attach row click via event delegation to avoid inline handlers
        tbody.addEventListener('click', (e) => {
            const row = e.target.closest('.incident-row');
            if (row && row.dataset.id) {
                window.location.href = `/incident/${encodeURIComponent(row.dataset.id)}`;
            }
        }, { once: true });

        // Re-apply search filter if active
        const searchInput = document.getElementById('search-input');
        if (searchInput && searchInput.value.trim()) {
            this._filterTable(searchInput.value.trim().toLowerCase());
        }
    }

    _statusBadgeClass(status) {
        const map = {
            active:      'badge-active',
            resolved:    'badge-resolved',
            reviewing:   'badge-reviewing',
            false_alarm: 'badge-false_alarm',
            flagged:     'badge-flagged'
        };
        return map[status] || 'badge-default';
    }

    formatTimeAgo(isoString) {
        if (!isoString) return '—';
        const diff = Math.floor((Date.now() - new Date(isoString).getTime()) / 1000);
        if (diff < 60)          return `${diff}s ago`;
        if (diff < 3600)        return `${Math.floor(diff / 60)} min ago`;
        if (diff < 86400)       return `${Math.floor(diff / 3600)} hr ago`;
        if (diff < 2592000)     return `${Math.floor(diff / 86400)} days ago`;
        return new Date(isoString).toLocaleDateString('en-IN');
    }

    // ── Alert Banner ────────────────────────────────────────────────────────

    updateAlertBanner(activeCount, incidents) {
        const banner = document.getElementById('sos-alert-banner');
        if (!banner) return;
        if (activeCount > 0) {
            banner.classList.remove('hidden');
            const msg = banner.querySelector('[data-sos-count]');
            if (msg) msg.textContent = activeCount;
        } else {
            banner.classList.add('hidden');
        }
    }

    // ── Charts ──────────────────────────────────────────────────────────────

    initCharts() {
        if (typeof Chart === 'undefined') return;

        // Trend chart
        const trendCanvas = document.getElementById('trend-chart');
        if (trendCanvas) {
            const labels = this._last7DayLabels();
            const mockTrend = [3, 7, 5, 12, 8, 15, 10];
            this.charts.trend = new Chart(trendCanvas.getContext('2d'), {
                type: 'line',
                data: {
                    labels,
                    datasets: [{
                        label: 'Incidents',
                        data: mockTrend,
                        borderColor: '#ef4444',
                        backgroundColor: 'rgba(239,68,68,0.15)',
                        tension: 0.4,
                        fill: true,
                        pointBackgroundColor: '#ef4444'
                    }]
                },
                options: {
                    responsive: true,
                    plugins: { legend: { labels: { color: '#d1d5db' } } },
                    scales: {
                        x: { ticks: { color: '#9ca3af' }, grid: { color: '#374151' } },
                        y: { ticks: { color: '#9ca3af' }, grid: { color: '#374151' }, beginAtZero: true }
                    }
                }
            });
        }

        // Response time chart
        const responseCanvas = document.getElementById('response-chart');
        if (responseCanvas) {
            const labels = this._last7DayLabels();
            const mockResponse = [4.2, 3.8, 5.1, 2.9, 4.7, 3.3, 4.0];
            this.charts.response = new Chart(responseCanvas.getContext('2d'), {
                type: 'bar',
                data: {
                    labels,
                    datasets: [{
                        label: 'Avg Response (min)',
                        data: mockResponse,
                        backgroundColor: 'rgba(245,158,11,0.7)',
                        borderColor: '#f59e0b',
                        borderWidth: 1
                    }]
                },
                options: {
                    responsive: true,
                    plugins: { legend: { labels: { color: '#d1d5db' } } },
                    scales: {
                        x: { ticks: { color: '#9ca3af' }, grid: { color: '#374151' } },
                        y: { ticks: { color: '#9ca3af' }, grid: { color: '#374151' }, beginAtZero: true }
                    }
                }
            });
        }
    }

    _last7DayLabels() {
        return Array.from({ length: 7 }, (_, i) => {
            const d = new Date();
            d.setDate(d.getDate() - (6 - i));
            return d.toLocaleDateString('en-IN', { month: 'short', day: 'numeric' });
        });
    }

    // ── Activity Feed ───────────────────────────────────────────────────────

    addActivity(message) {
        const feed = document.getElementById('activity-feed');
        if (!feed) return;
        const item = document.createElement('div');
        item.className = 'activity-item text-sm text-gray-300 py-1 border-b border-gray-700 animate-fadeIn';
        item.textContent = `[${new Date().toLocaleTimeString('en-IN', { timeZone: 'Asia/Kolkata' })}] ${message}`;
        feed.prepend(item);
        // Keep max 50 items
        while (feed.children.length > 50) feed.removeChild(feed.lastChild);
    }

    // ── Toast ───────────────────────────────────────────────────────────────

    showToast(message, type = 'info') {
        let container = document.getElementById('toast-container');
        if (!container) {
            container = document.createElement('div');
            container.id = 'toast-container';
            container.className = 'fixed bottom-4 right-4 z-50 flex flex-col gap-2';
            document.body.appendChild(container);
        }

        const colorMap = {
            success: 'bg-green-600',
            error:   'bg-red-600',
            warning: 'bg-yellow-500',
            info:    'bg-blue-600'
        };

        const toast = document.createElement('div');
        toast.className = `toast px-4 py-3 rounded shadow-lg text-white text-sm flex items-center gap-2 ${colorMap[type] || colorMap.info} transition-opacity duration-500`;
        const msgSpan = document.createElement('span');
        msgSpan.textContent = message;
        const closeBtn = document.createElement('button');
        closeBtn.className = 'ml-2 text-white opacity-70 hover:opacity-100';
        closeBtn.textContent = '✕';
        closeBtn.addEventListener('click', () => toast.remove());
        toast.appendChild(msgSpan);
        toast.appendChild(closeBtn);
        container.appendChild(toast);

        setTimeout(() => {
            toast.style.opacity = '0';
            setTimeout(() => toast.remove(), 500);
        }, 5000);
    }

    // ── Sidebar ─────────────────────────────────────────────────────────────

    initSidebar() {
        const toggle = document.getElementById('sidebar-toggle');
        if (toggle) {
            toggle.addEventListener('click', () => {
                document.body.classList.toggle('sidebar-open');
            });
        }

        // Mark active nav link
        const links = document.querySelectorAll('.sidebar-link, nav a');
        links.forEach(link => {
            if (link.href && window.location.pathname.startsWith(new URL(link.href, location.origin).pathname)) {
                link.classList.add('active');
            }
        });
    }

    // ── Clock ───────────────────────────────────────────────────────────────

    initClock() {
        const update = () => {
            const el = document.getElementById('clock');
            if (el) {
                el.textContent = new Date().toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' }) + ' IST';
            }
        };
        update();
        this.clockInterval = setInterval(update, 1000);
    }

    // ── Search / Filter ─────────────────────────────────────────────────────

    initSearch() {
        const input = document.getElementById('search-input');
        if (!input) return;
        let debounceTimer;
        input.addEventListener('input', () => {
            clearTimeout(debounceTimer);
            debounceTimer = setTimeout(() => {
                this._filterTable(input.value.trim().toLowerCase());
            }, 300);
        });
    }

    _filterTable(query) {
        const rows = document.querySelectorAll('#incidents-table .incident-row');
        let visible = 0;
        rows.forEach(row => {
            const searchText = row.dataset.search || row.textContent.toLowerCase();
            const matches = !query || searchText.includes(query);
            row.style.display = matches ? '' : 'none';
            if (matches) visible++;
        });

        // Empty state for filtered results
        let noMatch = document.getElementById('no-match-row');
        if (visible === 0 && query) {
            if (!noMatch) {
                const tbody = document.getElementById('incidents-table');
                const colCount = tbody
                    ? (tbody.closest('table')?.querySelector('thead tr')?.children.length || 6)
                    : 6;
                noMatch = document.createElement('tr');
                noMatch.id = 'no-match-row';
                const td = document.createElement('td');
                td.colSpan = colCount;
                td.className = 'text-center py-4 text-gray-400';
                td.textContent = `No incidents match "${query}"`;
                noMatch.appendChild(td);
                if (tbody) tbody.appendChild(noMatch);
            }
        } else {
            if (noMatch) noMatch.remove();
        }
    }

    // ── Auto-refresh ─────────────────────────────────────────────────────────

    startAutoRefresh() {
        this.refreshInterval = setInterval(() => {
            this.loadStats();
            this.loadIncidents();
        }, 10000);
    }

    // ── Sound Alert ──────────────────────────────────────────────────────────

    initSoundAlert() {
        const muteBtn = document.getElementById('mute-toggle');
        if (muteBtn) {
            muteBtn.textContent = this.prefs.sound === false ? '🔇' : '🔔';
            muteBtn.addEventListener('click', () => {
                this.prefs.sound = !this.prefs.sound;
                muteBtn.textContent = this.prefs.sound ? '🔔' : '🔇';
                this.savePrefs();
            });
        }
    }

    playBeep() {
        try {
            if (!this.audioCtx) {
                this.audioCtx = new (window.AudioContext || window.webkitAudioContext)();
            }
            const oscillator = this.audioCtx.createOscillator();
            const gainNode = this.audioCtx.createGain();
            oscillator.connect(gainNode);
            gainNode.connect(this.audioCtx.destination);
            oscillator.type = 'sine';
            oscillator.frequency.setValueAtTime(880, this.audioCtx.currentTime);
            gainNode.gain.setValueAtTime(0.3, this.audioCtx.currentTime);
            gainNode.gain.exponentialRampToValueAtTime(0.0001, this.audioCtx.currentTime + 0.8);
            oscillator.start(this.audioCtx.currentTime);
            oscillator.stop(this.audioCtx.currentTime + 0.8);
        } catch (_) {
            // AudioContext may be blocked; silently ignore
        }
    }

    // ── CSV Export ───────────────────────────────────────────────────────────

    exportCSV() {
        const rows = document.querySelectorAll('#incidents-table .incident-row');
        if (rows.length === 0) {
            this.showToast('No incidents to export.', 'warning');
            return;
        }

        const headers = ['ID', 'Time', 'Phone', 'Zone', 'Trigger', 'Status'];
        const csvRows = [headers.join(',')];

        rows.forEach(row => {
            const cells = row.querySelectorAll('td');
            const values = Array.from(cells).map(td => `"${td.textContent.trim().replace(/"/g, '""')}"`);
            csvRows.push(values.join(','));
        });

        const blob = new Blob([csvRows.join('\n')], { type: 'text/csv;charset=utf-8;' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `raksha_incidents_${new Date().toISOString().slice(0, 10)}.csv`;
        a.click();
        URL.revokeObjectURL(url);
        this.showToast('CSV exported successfully.', 'success');
    }

    // ── LocalStorage Prefs ───────────────────────────────────────────────────

    loadPrefs() {
        try {
            this.prefs = JSON.parse(localStorage.getItem('raksha_prefs') || '{}');
        } catch (_) {
            this.prefs = {};
        }
        if (!('sound' in this.prefs)) this.prefs.sound = true;
    }

    savePrefs() {
        try {
            localStorage.setItem('raksha_prefs', JSON.stringify(this.prefs));
        } catch (_) {}
    }

    // ── Evidence Verification ────────────────────────────────────────────────

    async verifyEvidence(hash) {
        if (!hash) {
            this.showToast('No hash provided for verification.', 'warning');
            return null;
        }
        const data = await this.apiFetch('/evidence/verify', {
            method: 'POST',
            body: JSON.stringify({ hash })
        });
        if (!data) return null;
        if (data.verified) {
            this.showToast('Evidence verified ✓', 'success');
        } else {
            this.showToast('Evidence verification failed.', 'error');
        }
        return data;
    }

    // ── Page-specific Init ───────────────────────────────────────────────────

    initPage() {
        const page = document.body.dataset.page || '';

        // Always load stats + incidents on dashboard pages
        if (!page || page === 'dashboard') {
            this.loadStats();
            this.loadIncidents();
            this.initCharts();
            this.addActivity('Dashboard loaded.');
        }

        if (page === 'incidents') {
            this.loadIncidents();
        }

        if (page === 'analytics') {
            this.initCharts();
        }

        // Export button
        const exportBtn = document.getElementById('export-csv');
        if (exportBtn) {
            exportBtn.addEventListener('click', () => this.exportCSV());
        }
    }

    // ── Helpers ──────────────────────────────────────────────────────────────

    _escHtml(str) {
        return String(str)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    }

    _escAttr(str) {
        return String(str).replace(/"/g, '&quot;').replace(/'/g, '&#39;');
    }
}

const dashboard = new RakshaDashboard();
document.addEventListener('DOMContentLoaded', () => dashboard.init());
