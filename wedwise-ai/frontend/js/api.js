import { getIdToken } from "./firebase.js";

async function buildAuthHeaders(extraHeaders = {}, hasBody = false) {
  const token = await getIdToken(false);
  return {
    ...(hasBody ? { "Content-Type": "application/json" } : {}),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...extraHeaders,
  };
}

async function request(path, options = {}) {
  const hasBody = Boolean(options.body);
  const headers = await buildAuthHeaders(options.headers || {}, hasBody);
  const cfg = {
    credentials: "same-origin",
    ...options,
    headers,
  };
  if (cfg.body && typeof cfg.body !== "string") {
    cfg.body = JSON.stringify(cfg.body);
  }
  const res = await fetch(path, cfg);
  const ct = res.headers.get("content-type") || "";
  const data = ct.includes("application/json") ? await res.json() : await res.text();
  if (!res.ok) {
    const err = new Error((data && typeof data === "object" && data.error) || `Request failed (${res.status})`);
    err.status = res.status;
    err.data = data;
    throw err;
  }
  return data;
}

export async function fetchAuthBlobUrl(path) {
  const headers = await buildAuthHeaders({}, false);
  const res = await fetch(path, { headers, credentials: "same-origin" });
  if (!res.ok) throw new Error(`Unable to fetch protected resource (${res.status})`);
  const blob = await res.blob();
  return URL.createObjectURL(blob);
}

export async function downloadAuthFile(path, filename) {
  const url = await fetchAuthBlobUrl(path);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export const api = {
  health: () => request("/api/health"),
  firebaseConfig: () => request("/api/firebase-config"),
  validateWeddingCode: (code) => request(`/api/weddings/validate-code?code=${encodeURIComponent(code)}`),
  me: () => request("/api/auth/me"),
  logout: () => request("/api/auth/logout", { method: "POST" }),

  // Organiser Auth & Wedding
  organiserRegister: (payload) => request("/api/organiser/register", { method: "POST", body: payload }),
  organiserLogin: (payload) => request("/api/organiser/login", { method: "POST", body: payload }),
  updateWedding: (payload) => request("/api/organiser/wedding", { method: "PUT", body: payload }),
  overview: (eventType = "reception") => request(`/api/organiser/overview?event_type=${encodeURIComponent(eventType)}`),

  // Guests
  listGuests: (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return request(`/api/organiser/guests${qs ? `?${qs}` : ""}`);
  },
  updateGuest: (id, payload) => request(`/api/organiser/guests/${encodeURIComponent(id)}`, { method: "PATCH", body: payload }),
  addWalkIn: (payload) => request("/api/organiser/walk-in", { method: "POST", body: payload }),
  exportGuestsCsv: () => downloadAuthFile("/api/organiser/export-guests", "wedwise-guests.csv"),

  // AI Seating & Map
  getSeatingMap: (eventType = "reception") => request(`/api/organiser/seating-map?event_type=${encodeURIComponent(eventType)}`),
  runAllocate: (payload) => request("/api/organiser/allocate", { method: "POST", body: payload }),
  moveGuest: (payload) => request("/api/organiser/move-guest", { method: "POST", body: payload }),

  // QR Check-In
  checkinSearch: (q, eventType = "reception") =>
    request(`/api/organiser/checkin/search?q=${encodeURIComponent(q)}&event_type=${encodeURIComponent(eventType)}`),
  checkin: (payload) => request("/api/organiser/checkin", { method: "POST", body: payload }),

  // Emergency & Damage Alerts
  getEmergencies: (eventType = "reception") => request(`/api/organiser/emergencies?event_type=${encodeURIComponent(eventType)}`),
  approveEmergency: (payload) => request("/api/organiser/emergencies/approve", { method: "POST", body: payload }),
  rejectEmergency: (payload) => request("/api/organiser/emergencies/reject", { method: "POST", body: payload }),
  getDamageAlerts: (eventType = "reception") => request(`/api/organiser/damage-alerts?event_type=${encodeURIComponent(eventType)}`),
  setTableCondition: (payload) => request("/api/organiser/tables/condition", { method: "POST", body: payload }),
  approveDamagePlan: (payload) => request("/api/organiser/damage-alerts/approve", { method: "POST", body: payload }),

  // Gift Ideas & Announcements
  getGifts: () => request("/api/gifts"),
  createGift: (payload) => request("/api/gifts", { method: "POST", body: payload }),
  updateGift: (id, payload) => request(`/api/gifts/${encodeURIComponent(id)}`, { method: "PUT", body: payload }),
  deleteGift: (id) => request(`/api/gifts/${encodeURIComponent(id)}`, { method: "DELETE" }),
  getAnnouncements: () => request("/api/announcements"),
  createAnnouncement: (payload) => request("/api/announcements", { method: "POST", body: payload }),
  deleteAnnouncement: (id) => request(`/api/announcements/${encodeURIComponent(id)}`, { method: "DELETE" }),

  // Guest Portal
  guestRegister: (payload) => request("/api/guest/register", { method: "POST", body: payload }),
  guestLogin: (payload) => request("/api/guest/login", { method: "POST", body: payload }),
  guestDashboard: () => request("/api/guest/dashboard"),
};
