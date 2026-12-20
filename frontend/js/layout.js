import { api } from "./api.js";
import { getFirebaseStatus, onSyncStateChange, signOutFirebase } from "./firebase.js";
import { setAuth, state } from "./state.js";
import { esc, icons, showToast } from "./ui.js";

function renderSyncBadge() {
  const status = getFirebaseStatus().syncState;
  if (!state.firebaseConfigured || status === "offline") {
    return `<span class="badge badge-grey" id="nav-sync-badge" style="font-size:0.7rem;" title="Firebase is not configured yet">○ Offline</span>`;
  }
  if (status === "error") {
    return `<span class="badge badge-red" id="nav-sync-badge" style="font-size:0.7rem;" title="Real-time sync error — check connection or Firestore rules">● Sync Error</span>`;
  }
  if (status === "live") {
    return `<span class="badge badge-green" id="nav-sync-badge" style="font-size:0.7rem;" title="Connected to Firestore real-time updates">● Live</span>`;
  }
  return `<span class="badge badge-gold" id="nav-sync-badge" style="font-size:0.7rem;" title="Firebase ready">● Connected</span>`;
}

let _syncBadgeBound = false;
function ensureSyncBadgeListener() {
  if (_syncBadgeBound) return;
  _syncBadgeBound = true;
  onSyncStateChange(() => {
    const el = document.getElementById("nav-sync-badge");
    if (!el) return;
    const tmp = document.createElement("div");
    tmp.innerHTML = renderSyncBadge();
    const fresh = tmp.firstElementChild;
    if (fresh) el.replaceWith(fresh);
  });
}

export function renderNavbar() {
  ensureSyncBadgeListener();
  const syncBadge = renderSyncBadge();
  const right = state.authenticated
    ? state.role === "organiser"
      ? `
        ${syncBadge}
        <span class="wedding-code-pill text-xs">${esc(state.wedding?.wedding_code || "")}</span>
        <a class="nav-link" href="#/reception/overview">${esc(state.wedding?.couple_names || "Dashboard")}</a>
        <button class="btn btn-outline btn-sm" id="nav-logout">${icons.logout} Sign Out</button>
      `
      : `
        ${syncBadge}
        <a class="nav-link" href="#/guest/dashboard">My Pass & Table</a>
        <a class="nav-link" href="#/gifts">Gift Ideas</a>
        <button class="btn btn-outline btn-sm" id="nav-logout">${icons.logout} Sign Out</button>
      `
    : `
      <a class="nav-link" href="#/">Home</a>
      <a class="nav-link" href="#/guest/login">Guest Portal</a>
      <a class="btn btn-primary btn-sm" href="#/organiser/login">Organiser Login</a>
    `;

  return `
    <header class="navbar">
      <div class="container navbar-inner">
        <a href="#/" class="brand">
          <span class="brand-mark">${icons.rings}</span>
          <span>WedWise <span class="gold">AI</span></span>
        </a>
        <nav class="nav-links" aria-label="Main navigation">${right}</nav>
      </div>
    </header>
  `;
}

export function bindNavbar(navigate) {
  document.getElementById("nav-logout")?.addEventListener("click", async () => {
    try { await api.logout(); } catch { /* ignore */ }
    await signOutFirebase();
    setAuth({ authenticated: false });
    showToast("Signed out safely.");
    navigate("#/");
  });
}

// Permanent, elegant sidebar with EXACTLY THREE main navigation sections:
// 1. RECEPTION  |  2. MARRIAGE  |  3. GIFT IDEAS
export function wrapOrganiserLayout(activeKey, contentHtml) {
  const link = (key, href, icon, label) =>
    `<a class="sidebar-link ${activeKey === key ? "active" : ""}" href="${href}">${icon}<span>${label}</span></a>`;

  return `
    ${renderNavbar()}
    <div class="dash-layout">
      <aside class="sidebar" aria-label="Wedding Management Sections">
        <div class="sidebar-section">
          <div class="sidebar-section-title"><span>1. Reception</span></div>
          ${link("r-overview", "#/reception/overview", icons.grid, "Reception Overview")}
          ${link("r-guests", "#/reception/guests", icons.users, "Guest Registrations")}
          ${link("r-checkin", "#/reception/checkin", icons.qr, "QR Check-In")}
          ${link("r-allocate", "#/reception/allocate", icons.spark, "AI Seating Engine")}
          ${link("r-map", "#/reception/map", icons.map, "Seating Chart & Tables")}
          ${link("r-emergency", "#/reception/emergency", icons.alert, "Overflow & Emergency")}
          ${link("r-damage", "#/reception/damage", icons.alert, "Table Damage Alerts")}
        </div>

        <div class="sidebar-section">
          <div class="sidebar-section-title"><span>2. Marriage</span></div>
          ${link("m-overview", "#/marriage/details", icons.calendar, "Marriage Details")}
          ${link("m-map", "#/marriage/map", icons.map, "Marriage Seating Chart")}
          ${link("m-announcements", "#/marriage/announcements", icons.bell, "Announcements")}
        </div>

        <div class="sidebar-section">
          <div class="sidebar-section-title"><span>3. Gift Ideas</span></div>
          ${link("gifts", "#/gifts", icons.gift, "Gift Preferences")}
        </div>
      </aside>
      <main class="dash-main">${contentHtml}</main>
    </div>
  `;
}

export function wrapGuestLayout(activeKey, contentHtml) {
  const link = (key, href, icon, label) =>
    `<a class="sidebar-link ${activeKey === key ? "active" : ""}" href="${href}">${icon}<span>${label}</span></a>`;

  return `
    ${renderNavbar()}
    <div class="dash-layout">
      <aside class="sidebar" aria-label="Guest Portal Sections">
        <div class="sidebar-section">
          <div class="sidebar-section-title"><span>1. Reception</span></div>
          ${link("g-pass", "#/guest/dashboard", icons.qr, "My QR Pass & Table")}
        </div>
        <div class="sidebar-section">
          <div class="sidebar-section-title"><span>2. Marriage</span></div>
          ${link("g-marriage", "#/guest/dashboard#marriage", icons.calendar, "Ceremony & Venue")}
        </div>
        <div class="sidebar-section">
          <div class="sidebar-section-title"><span>3. Gift Ideas</span></div>
          ${link("gifts", "#/gifts", icons.gift, "Optional Gift List")}
        </div>
      </aside>
      <main class="dash-main">${contentHtml}</main>
    </div>
  `;
}
