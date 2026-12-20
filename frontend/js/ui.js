export function esc(v) {
  return String(v ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

export function fmtDate(str) {
  if (!str) return "—";
  const d = new Date(str.length === 10 ? `${str}T00:00:00` : str);
  if (Number.isNaN(d.getTime())) return esc(str);
  return d.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
}

export function statusBadge(status) {
  const map = {
    Arrived: "badge-green",
    Available: "badge-green",
    Registered: "badge-gold",
    Occupied: "badge-grey",
    Damaged: "badge-red",
    "Under Maintenance": "badge-red",
    Unavailable: "badge-red",
    Cancelled: "badge-red",
    Pending: "badge-gold",
    Approved: "badge-green",
    Rejected: "badge-red",
    Open: "badge-red",
    Resolved: "badge-green",
  };
  return `<span class="badge ${map[status] || "badge-gold"}">${esc(status)}</span>`;
}

export function showToast(msg, type = "success") {
  const root = document.getElementById("toast-root");
  if (!root) return;
  const el = document.createElement("div");
  el.className = `toast ${type === "error" ? "toast-error" : "toast-success"}`;
  el.textContent = msg;
  root.appendChild(el);
  setTimeout(() => {
    el.style.opacity = "0";
    el.style.transition = "opacity 0.25s";
    setTimeout(() => el.remove(), 260);
  }, 3600);
}

export function showModal({ title, bodyHtml, confirmLabel, cancelLabel = "Close", onConfirm }) {
  const root = document.getElementById("modal-root");
  if (!root) return;
  root.innerHTML = `
    <div class="modal-backdrop" id="ww-modal">
      <div class="modal-panel" role="dialog" aria-modal="true">
        <div class="flex items-center justify-between mb-2">
          <h3 style="font-size:1.35rem;">${esc(title)}</h3>
          <button type="button" class="btn btn-outline btn-sm" id="ww-modal-close">✕</button>
        </div>
        <div class="text-sm">${bodyHtml}</div>
        <div class="flex gap-2 justify-between mt-3">
          <button type="button" class="btn btn-outline" id="ww-modal-cancel">${esc(cancelLabel)}</button>
          ${onConfirm ? `<button type="button" class="btn btn-primary" id="ww-modal-ok">${esc(confirmLabel || "Confirm")}</button>` : ""}
        </div>
      </div>
    </div>
  `;
  const close = () => { root.innerHTML = ""; };
  root.querySelector("#ww-modal-close")?.addEventListener("click", close);
  root.querySelector("#ww-modal-cancel")?.addEventListener("click", close);
  root.querySelector("#ww-modal")?.addEventListener("click", (e) => {
    if (e.target.id === "ww-modal") close();
  });
  root.querySelector("#ww-modal-ok")?.addEventListener("click", async () => {
    if (onConfirm) {
      const keepOpen = await onConfirm();
      if (keepOpen === false) return;
    }
    close();
  });
}

export function copyText(text, label = "Copied") {
  navigator.clipboard?.writeText(text).then(
    () => showToast(`${label}: ${text}`),
    () => showToast("Copy failed — please copy manually.", "error")
  );
}

export function buildDonutChart(segments, centerValue, centerLabel) {
  const total = segments.reduce((a, s) => a + s.value, 0);
  if (!total) {
    return `<div class="donut-ring" style="background:#EFE8DC;"><div class="donut-hole"><strong style="font-family:var(--font-serif);font-size:1.25rem;">0%</strong><span class="text-xs text-muted">${esc(centerLabel)}</span></div></div>`;
  }
  let acc = 0;
  const stops = segments
    .filter((s) => s.value > 0)
    .map((s) => {
      const start = acc;
      acc += (s.value / total) * 100;
      return `${s.color} ${start.toFixed(1)}% ${acc.toFixed(1)}%`;
    })
    .join(", ");
  return `
    <div class="donut-ring" style="background:conic-gradient(${stops});" role="img" aria-label="${esc(centerLabel)} chart">
      <div class="donut-hole">
        <strong style="font-family:var(--font-serif);font-size:1.28rem;color:var(--charcoal);">${esc(centerValue)}</strong>
        <span class="text-xs text-muted">${esc(centerLabel)}</span>
      </div>
    </div>
  `;
}

export const icons = {
  rings: `<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="9" cy="12" r="5"/><circle cx="15" cy="12" r="5"/></svg>`,
  grid: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/></svg>`,
  users: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>`,
  qr: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/><path d="M14 14h3v3h-3zM20 14v3M14 20h6"/></svg>`,
  spark: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="m12 3 1.9 5.8a2 2 0 0 0 1.3 1.3L21 12l-5.8 1.9a2 2 0 0 0-1.3 1.3L12 21l-1.9-5.8a2 2 0 0 0-1.3-1.3L3 12l5.8-1.9a2 2 0 0 0 1.3-1.3Z"/></svg>`,
  map: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="3 6 9 3 15 6 21 3 21 18 15 21 9 18 3 21"/><line x1="9" y1="3" x2="9" y2="18"/><line x1="15" y1="6" x2="15" y2="21"/></svg>`,
  alert: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="m21.7 18-8-14a2 2 0 0 0-3.4 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.7-3Z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>`,
  wheelchair: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="4" r="2"/><path d="M10 9h4l1 5h4"/><circle cx="10" cy="17" r="4"/></svg>`,
  gift: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="8" width="18" height="4" rx="1"/><path d="M12 8v13"/><path d="M19 12v7a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2v-7"/></svg>`,
  calendar: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="4" width="18" height="18" rx="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/></svg>`,
  logout: `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" y1="12" x2="9" y2="12"/></svg>`,
  copy: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>`,
  bell: `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/></svg>`,
};
