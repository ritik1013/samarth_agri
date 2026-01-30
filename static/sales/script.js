// --- Constants ---
const API_BASE = '/api/v1';
const AUTH_URL = '/auth/login';

// --- State ---
let authToken = localStorage.getItem('samarth_token');
let currentUser = localStorage.getItem('samarth_user');
let currentView = 'zones'; // zones, clients, detail
let selectedZone = null;
let selectedClient = null;

// --- DOM Elements ---
const loginView = document.getElementById('login-view');
const appView = document.getElementById('app-view');
const backBtn = document.getElementById('back-btn');
const screenTitle = document.getElementById('screen-title');
const errorMsg = document.getElementById('error-msg');
const userDisplay = document.getElementById('user-display');
const contentArea = document.getElementById('content-area');

// --- Initialization ---
if (authToken) {
    showApp();
    loadZones();
} else {
    showLogin();
}

// --- Auth Logic ---
// --- Auth Logic ---
document.getElementById('login-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const user = document.getElementById('username').value;
    const pass = document.getElementById('password').value;

    try {
        const formData = new FormData();
        formData.append('username', user);
        formData.append('password', pass);

        const res = await fetch(AUTH_URL, {
            method: 'POST',
            body: formData
        });

        if (!res.ok) throw new Error('Invalid Credentials');

        const data = await res.json();
        authToken = data.access_token;
        currentUser = data.username;
        localStorage.setItem('samarth_token', authToken);
        localStorage.setItem('samarth_user', currentUser);

        showApp();
        loadZones();
    } catch (err) {
        errorMsg.innerText = err.message;
        errorMsg.style.display = 'block';
    }
});

function toggleLogout() {
    const pop = document.getElementById('logout-popover');
    pop.style.display = pop.style.display === 'block' ? 'none' : 'block';
}

function logout() {
    localStorage.removeItem('samarth_token');
    location.reload();
}
// Remove direct click listener as we use onclick in HTML now
// userDisplay.addEventListener('click', logout);

// --- Navigation ---
function showLogin() {
    loginView.style.display = 'flex';
    appView.style.display = 'none';
}

function showApp() {
    loginView.style.display = 'none';
    appView.style.display = 'block';
    userDisplay.innerText = currentUser ? currentUser.substring(0, 2).toUpperCase() : 'SP';
}

function updateHeader(title, showBack = false) {
    screenTitle.innerText = title;
    backBtn.style.display = showBack ? 'block' : 'none';
}

backBtn.addEventListener('click', () => {
    if (currentView === 'clients') {
        currentView = 'zones';
        document.getElementById('zone-list-container').style.display = 'block';
        document.getElementById('client-list-container').style.display = 'none';
        updateHeader('My Zones');
    } else if (currentView === 'detail') {
        currentView = 'clients';
        document.getElementById('client-list-container').style.display = 'block';
        document.getElementById('client-detail-container').style.display = 'none';
        updateHeader(selectedZone.name, true);
    }
});

// --- Data Fetching ---
async function fetchAPI(endpoint) {
    const res = await fetch(`${API_BASE}${endpoint}`, {
        headers: { 'Authorization': `Bearer ${authToken}` }
    });
    if (res.status === 401) logout();
    return await res.json();
}

async function loadZones() {
    try {
        const zones = await fetchAPI('/zones');
        const list = document.getElementById('zone-list-container');
        list.innerHTML = zones.map(z => `
            <div class="zone-card" onclick="openZone('${z.id}', '${z.name}')">
                <div class="zone-meta">
                    <h3>${z.name}</h3>
                    <span class="client-count">${z.client_count} Clients</span>
                </div>
                <div style="font-size: 1.2rem; color: #ccc;">›</div>
            </div>
        `).join('');

        currentView = 'zones';
        updateHeader('My Zones');
        list.style.display = 'block';
        document.getElementById('client-list-container').style.display = 'none';
        document.getElementById('client-detail-container').style.display = 'none';
    } catch (err) {
        console.error(err);
    }
}

window.openZone = async (id, name) => {
    selectedZone = { id, name };
    const clients = await fetchAPI(`/clients/${id}`);

    const list = document.getElementById('client-list-container');
    list.innerHTML = clients.map(c => `
        <div class="client-card" onclick="openDetail('${c.id}')">
            <div class="status-indicator status-${c.status}"></div>
            <div class="client-info">
                <h4>${c.name}</h4>
                <span class="balance-label">Outstanding</span>
            </div>
            <div class="balance-display">
                <span class="balance-amount">₹${(c.balance).toLocaleString()}</span>
                <span style="font-size: 0.8rem; color: ${getColor(c.status)}">●</span>
            </div>
        </div>
    `).join('');

    currentView = 'clients';
    updateHeader(name, true);
    document.getElementById('zone-list-container').style.display = 'none';
    list.style.display = 'grid';
    list.style.gap = '1rem';
};

window.openDetail = async (id) => {
    const detail = await fetchAPI(`/client/${id}/detail`);

    document.getElementById('dt-name').innerText = detail.name;
    document.getElementById('dt-total').innerText = `₹${detail.total.toLocaleString()}`;

    document.getElementById('dt-d0').innerText = `₹${detail.d0.toLocaleString()}`;
    document.getElementById('dt-d30').innerText = `₹${detail.d30.toLocaleString()}`;
    document.getElementById('dt-d60').innerText = `₹${detail.d60.toLocaleString()}`;
    document.getElementById('dt-d90').innerText = `₹${detail.d90.toLocaleString()}`;
    document.getElementById('dt-d120').innerText = `₹${detail.d120.toLocaleString()}`;
    document.getElementById('dt-d150').innerText = `₹${detail.d150.toLocaleString()}`;

    currentView = 'detail';
    updateHeader('Client Details', true);
    document.getElementById('client-list-container').style.display = 'none';
    document.getElementById('client-detail-container').style.display = 'block';
};

function getColor(status) {
    if (status === 'high') return 'var(--danger)';
    if (status === 'mid') return 'var(--warning)';
    return 'var(--success)';
}
