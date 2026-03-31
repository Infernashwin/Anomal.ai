// Dashboard Logic
const API_URL = 'http://localhost:8000/api/alerts/';
const FEED_CONTAINER = document.getElementById('alerts-list');
const SUMMARY_LIST = document.getElementById('summary-list');
const REFRESH_BTN = document.getElementById('refresh-btn');

let displayedAlertIds = new Set();
let allAlerts = [];
let pollingInterval;
let isPolling = true;

// Tab Logic
const navLiveFeed = document.getElementById('nav-live-feed');
const navSummary = document.getElementById('nav-summary');
const viewLiveFeed = document.getElementById('live-feed-view');
const viewSummary = document.getElementById('summary-view');
const headerTitle = document.getElementById('main-header-title');

navLiveFeed.addEventListener('click', () => {
    navLiveFeed.classList.add('active');
    navSummary.classList.remove('active');
    viewLiveFeed.classList.remove('hidden');
    viewSummary.classList.add('hidden');
    headerTitle.innerText = "Live Event Feed";
});

navSummary.addEventListener('click', () => {
    navSummary.classList.add('active');
    navLiveFeed.classList.remove('active');
    viewSummary.classList.remove('hidden');
    viewLiveFeed.classList.add('hidden');
    headerTitle.innerText = "Problem Summary";
    buildSummaryView(); // Rebuild dynamically when viewed
});

// Utility to format timestamp
function formatTime(isoString) {
    const date = new Date(isoString);
    return date.toLocaleString();
}

// Create Card DOM Element (Live Feed)
function createAlertCard(alert) {
    const card = document.createElement('div');
    card.className = 'alert-card';
    card.id = `alert-${alert.id}`;

    const iconLetter = alert.table_name.charAt(0).toUpperCase();
    const tagClass = alert.classification ? alert.classification : "PENDING CLASSIFICATION";

    card.innerHTML = `
        <div class="alert-icon">${iconLetter}</div>
        <div class="alert-content">
            <div class="alert-header">
                <span class="alert-title">
                    Anomaly Detected 
                    <span class="tag">${alert.table_name.toUpperCase()} / ROW ${alert.row_id}</span>
                    <span class="tag" style="background: rgba(188, 140, 255, 0.2); color: var(--accent-purple);">${tagClass}</span>
                </span>
                <span class="alert-time">${formatTime(alert.created_at)}</span>
            </div>
            <div class="alert-body">
                ${alert.anomaly_description}
            </div>
        </div>
    `;
    return card;
}

// Fetch Alerts
async function fetchAlerts() {
    if (!isPolling) return;
    try {
        const response = await fetch(API_URL);
        if (!response.ok) throw new Error('API Error');
        const data = await response.json();
        
        allAlerts = data.alerts; // Store globally for the summary view
        let isViewDirty = false;
        
        // 1. Differential Update: Check for newly classified items
        data.alerts.forEach(alert => {
            if (displayedAlertIds.has(alert.id)) {
                const card = document.getElementById(`alert-${alert.id}`);
                if (card && alert.classification) {
                    const tagEls = card.querySelectorAll('.tag');
                    if (tagEls.length > 1) {
                        const classTag = tagEls[1];
                        // Robust comparison ignoring whitespace or CSS transform discrepancies
                        if (classTag.textContent.trim() !== alert.classification) {
                            classTag.textContent = alert.classification;
                            // Add a fast visual flare to prove it updated asynchronously 
                            classTag.style.transition = 'background 0.3s, color 0.3s';
                            classTag.style.background = 'rgba(188, 140, 255, 0.7)';
                            classTag.style.color = '#fff';
                            setTimeout(() => { 
                                classTag.style.background = 'rgba(188, 140, 255, 0.2)'; 
                                classTag.style.color = 'var(--accent-purple)';
                            }, 500);
                            isViewDirty = true;
                        }
                    }
                }
            }
        });
        
        // 2. Insert structurally new items
        const newAlerts = data.alerts.filter(a => !displayedAlertIds.has(a.id));
        
        if (newAlerts.length > 0) {
            isViewDirty = true;
            const emptyState = document.querySelector('#live-feed-view .empty-state');
            if (emptyState) emptyState.remove();

            newAlerts.forEach(alert => {
                displayedAlertIds.add(alert.id);
                const card = createAlertCard(alert);
                FEED_CONTAINER.prepend(card);
            });
        }
        
        // Rebuild summary view if anything changed and the tab is active
        if (isViewDirty && navSummary.classList.contains('active')) {
            buildSummaryView();
        }
        
        if (displayedAlertIds.size === 0 && !document.querySelector('#live-feed-view .empty-state')) {
            FEED_CONTAINER.innerHTML = `<div class="empty-state">No anomalies detected yet. Waiting for events...</div>`;
        }
    } catch (error) {
        console.error("Failed to connect to backend", error);
    }
}

// Build Problem Summary View
function buildSummaryView() {
    SUMMARY_LIST.innerHTML = '';
    
    if (allAlerts.length === 0) {
        SUMMARY_LIST.innerHTML = `<div class="empty-state">System is clean! No anomalies to summarize.</div>`;
        return;
    }

    // Group alerts by classification
    let groups = {};
    allAlerts.forEach(a => {
        const cls = a.classification || "Pending Classification";
        if (!groups[cls]) groups[cls] = [];
        groups[cls].push(a);
    });

    for (let cls in groups) {
        const groupAlerts = groups[cls];
        const acc = document.createElement('div');
        acc.className = 'accordion';
        acc.innerHTML = `
            <div class="accordion-header">
                <div style="display:flex; align-items:center; gap: 12px;">
                    <span>${cls}</span>
                    <span class="accordion-count">${groupAlerts.length}</span>
                </div>
                <button class="btn resolve-all-btn" style="padding: 4px 10px; font-size: 0.8rem; background: var(--accent-green); border:none;" data-category="${cls}">Resolve Category</button>
            </div>
            <div class="accordion-content"></div>
        `;
        
        const contentDiv = acc.querySelector('.accordion-content');
        
        acc.querySelector('.accordion-header').addEventListener('click', (e) => {
            if(e.target.classList.contains('resolve-all-btn')) return; // ignore clicks on the resolve button itself
            acc.classList.toggle('open');
        });

        // Bulk Resolve Action
        const bulkBtn = acc.querySelector('.resolve-all-btn');
        bulkBtn.addEventListener('click', async (e) => {
            e.stopPropagation();
            const originalText = bulkBtn.innerText;
            bulkBtn.innerText = "Processing...";
            try {
                const payload = { "category": cls };
                const resp = await fetch('http://localhost:8000/api/alerts/category/resolve_all', { 
                    method: 'PUT',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(payload)
                });
                const json = await resp.json();
                if(json.status === "success") {
                    // Update frontend state
                    const clearedIds = json.cleared_ids || [];
                    allAlerts = allAlerts.filter(a => !clearedIds.includes(a.id));
                    clearedIds.forEach(id => {
                        displayedAlertIds.delete(id);
                        const feedDom = document.getElementById(`alert-${id}`);
                        if(feedDom) feedDom.remove();
                    });
                    
                    // Slide up & remove the entire accordion group natively
                    acc.style.transition = 'opacity 0.3s ease, transform 0.3s ease';
                    acc.style.opacity = '0';
                    acc.style.transform = 'translateY(-10px)';
                    setTimeout(() => acc.remove(), 300);
                }
            } catch (err) {
                console.error("Bulk resolve failed: ", err);
                bulkBtn.innerText = originalText;
            }
        });

        groupAlerts.forEach(a => {
            const sc = document.createElement('div');
            sc.className = 'summary-container';
            sc.innerHTML = `
                <div class="swipe-card ${a.is_resolved ? 'resolved' : ''}" style="transition: transform 0.3s ease-out, opacity 0.3s;">
                    <div class="alert-info">
                        <h4>${a.table_name.toUpperCase()} / ROW ${a.row_id}</h4>
                        <p>${a.anomaly_description}</p>
                    </div>
                    <div class="toggle-switch ${a.is_resolved ? 'on' : ''}" data-id="${a.id}"></div>
                </div>
            `;
            
            // Toggle API Logic (Now resolves & clears instantly)
            const toggleBtn = sc.querySelector('.toggle-switch');
            const swipeCard = sc.querySelector('.swipe-card');
            
            toggleBtn.addEventListener('click', async (e) => {
                e.stopPropagation();
                try {
                    const resp = await fetch(`http://localhost:8000/api/alerts/${a.id}/resolve`, { method: 'PUT' });
                    const json = await resp.json();
                    
                    // User requested to immediately clear the item from the system!
                    if(json.status === "success" && json.is_resolved) {
                        toggleBtn.classList.add('on');
                        swipeCard.style.transform = 'translateX(-100vw)';
                        swipeCard.style.opacity = '0';
                        
                        setTimeout(() => { 
                            sc.remove(); 
                            allAlerts = allAlerts.filter(alertItem => alertItem.id !== a.id);
                            displayedAlertIds.delete(a.id);
                            const feedDom = document.getElementById(`alert-${a.id}`);
                            if(feedDom) feedDom.remove();
                            
                            const countLabel = acc.querySelector('.accordion-count');
                            const currentCount = parseInt(countLabel.innerText);
                            countLabel.innerText = currentCount - 1;
                            if(currentCount - 1 <= 0) acc.remove();
                        }, 300);
                    }
                } catch (e) { console.error("Toggle Failed", e); }
            });

            contentDiv.appendChild(sc);
        });
        SUMMARY_LIST.appendChild(acc);
    }
}

// Toggle Polling
REFRESH_BTN.addEventListener('click', () => {
    isPolling = !isPolling;
    if (isPolling) {
        REFRESH_BTN.innerText = "Pause Feed";
        REFRESH_BTN.style.background = "var(--panel-bg)";
        fetchAlerts(); 
    } else {
        REFRESH_BTN.innerText = "Resume Feed";
        REFRESH_BTN.style.background = "var(--accent-red)";
        REFRESH_BTN.style.color = "#fff";
    }
});

// Init
fetchAlerts();
pollingInterval = setInterval(fetchAlerts, 2000);
