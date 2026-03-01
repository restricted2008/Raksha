// RAKSHA Dashboard JS
const API_BASE = '/api';
let token = localStorage.getItem('raksha_token');

async function apiFetch(path, opts = {}) {
    const res = await fetch(API_BASE + path, {
        ...opts,
        headers: { 'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json', ...(opts.headers || {}) }
    });
    if (res.status === 401) { window.location = '/login'; return null; }
    return res.json();
}

async function loadStats() {
    const data = await apiFetch('/dashboard/stats');
    if (!data) return;
    document.getElementById('stat-active').textContent = data.active_incidents;
    document.getElementById('stat-resolved').textContent = data.resolved_incidents;
    document.getElementById('stat-total').textContent = data.total_incidents;
    document.getElementById('stat-users').textContent = data.total_users;
    document.getElementById('stat-flags').textContent = data.pending_abuse_flags;
}

async function loadIncidents() {
    const data = await apiFetch('/dashboard/incidents?per_page=20');
    if (!data) return;
    const tbody = document.getElementById('incidents-table');
    if (!data.items || data.items.length === 0) {
        tbody.innerHTML = '<tr><td colspan="6" class="text-center py-4 text-muted">No incidents found</td></tr>';
        return;
    }
    tbody.innerHTML = data.items.map(i => `
        <tr>
            <td><code>${i.id.substring(0, 8)}</code></td>
            <td>${new Date(i.created_at).toLocaleString('en-IN')}</td>
            <td>${i.source_phone || '-'}</td>
            <td>${i.location_zone || 'Unknown'}</td>
            <td><span class="badge bg-secondary">${i.trigger_type}</span></td>
            <td><span class="status-${i.status}">${i.status}</span></td>
        </tr>
    `).join('');
}

function updateClock() {
    document.getElementById('clock').textContent = new Date().toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' }) + ' IST';
}

// Refresh every 10 seconds
loadStats();
loadIncidents();
setInterval(() => { loadStats(); loadIncidents(); }, 10000);
setInterval(updateClock, 1000);
updateClock();
