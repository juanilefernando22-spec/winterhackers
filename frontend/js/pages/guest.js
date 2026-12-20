import { api, downloadAuthFile, fetchAuthBlobUrl } from "../api.js";
import { clearListeners, registerListener, subscribeQuery } from "../firebase.js";
import { bindNavbar, wrapGuestLayout } from "../layout.js";
import { state } from "../state.js";
import { esc, fmtDate, icons, showToast, statusBadge } from "../ui.js";

export async function renderGuestDashboard(root, navigate) {
  root.innerHTML = wrapGuestLayout("g-pass", `<div class="loading-box"><span class="spinner"></span> Loading your live wedding pass...</div>`);
  bindNavbar(navigate);

  let qrBlobUrl = "";
  registerListener(() => {
    if (qrBlobUrl) {
      URL.revokeObjectURL(qrBlobUrl);
      qrBlobUrl = "";
    }
  });
  const render = async () => {
    const { guest, wedding, reception_assignment, marriage_assignment, announcements, gifts } = await api.guestDashboard();
    if (!qrBlobUrl) {
      try {
        qrBlobUrl = await fetchAuthBlobUrl(guest.qr_url);
      } catch {
        qrBlobUrl = "";
      }
    }
    root.innerHTML = wrapGuestLayout(
      "g-pass",
      `
      <div class="page-head">
        <div>
          <span class="eyebrow">${icons.rings} ${esc(wedding.couple_names)}</span>
          <h1 class="mt-2">Welcome, ${esc(guest.full_name)}</h1>
          <p>${esc(wedding.wedding_name)} &middot; Registration ID: <strong>${esc(guest.registration_id)}</strong></p>
        </div>
        <button class="btn btn-primary" id="guest-dl-qr">Download QR Pass</button>
      </div>

      <div class="grid-2 mb-3">
        <div class="card card-gold text-center">
          <div class="text-xs font-bold text-muted" style="text-transform:uppercase;letter-spacing:0.1em;">Your Entrance QR Pass</div>
          <div class="qr-frame mt-2">
            ${qrBlobUrl ? `<img src="${qrBlobUrl}" alt="QR pass for ${esc(guest.registration_id)}" width="210" height="210" />` : `<div class="text-xs text-muted">Loading QR pass...</div>`}
          </div>
          <p class="text-xs text-muted mt-2">Present this QR code at the welcome desk to check in and view your table instantly.</p>
          <div class="mt-2 flex gap-2" style="justify-content:center;flex-wrap:wrap;">
            ${statusBadge(guest.reception_status)}
            <span class="badge badge-blush">${guest.attending_count} Attending</span>
            ${guest.has_wheelchair ? `<span class="badge badge-blue">${icons.wheelchair} Wheelchair Reserved</span>` : ""}
          </div>
        </div>

        <div style="display:flex;flex-direction:column;gap:1rem;">
          <div class="card">
            <div class="flex items-center justify-between mb-1">
              <h3 style="font-size:1.15rem;">Reception Seating</h3>
              ${statusBadge(guest.reception_status)}
            </div>
            <div class="text-sm font-semibold mt-1" style="color:var(--gold-dark);" id="live-reception-seat">
              ${reception_assignment.assigned ? esc(reception_assignment.summary) : "Seat allocation pending — check back shortly"}
            </div>
            <div class="text-xs text-muted mt-1">${fmtDate(wedding.reception_date)} at ${esc(wedding.reception_time)} &middot; ${esc(wedding.reception_venue)}</div>
          </div>

          <div class="card card-blush" id="marriage">
            <div class="flex items-center justify-between mb-1">
              <h3 style="font-size:1.15rem;">Marriage Ceremony Seating</h3>
              ${statusBadge(guest.marriage_status)}
            </div>
            <div class="text-sm font-semibold mt-1" style="color:var(--gold-dark);" id="live-marriage-seat">
              ${marriage_assignment.assigned ? esc(marriage_assignment.summary) : "Ceremony seating pending"}
            </div>
            <div class="text-xs text-muted mt-1">${fmtDate(wedding.wedding_date)} at ${esc(wedding.marriage_time)} &middot; ${esc(wedding.marriage_venue)}</div>
          </div>
        </div>
      </div>

      <div class="grid-2">
        <div class="card">
          <h3 style="font-size:1.15rem;" class="mb-2">Your Registration Details</h3>
          <div class="text-sm" style="display:grid;gap:0.4rem;">
            <div><strong>Invitation ID:</strong> ${esc(guest.invitation_id)}</div>
            <div><strong>Mobile:</strong> ${esc(guest.phone)}</div>
            <div><strong>Party Size:</strong> ${guest.attending_count} (incl. ${guest.family_count} family member(s))</div>
            <div><strong>Food Preference:</strong> ${esc(guest.food_preference)}</div>
            <div><strong>Group:</strong> ${esc(guest.group_name || "—")}</div>
          </div>
          <p class="text-xs text-muted mt-2">Privacy guarantee: Firestore Security Rules isolate your profile and seating — no other guest can view your details.</p>
        </div>

        <div class="card">
          <div class="flex items-center justify-between mb-2">
            <h3 style="font-size:1.15rem;">Announcements & Gifts</h3>
            <a class="btn btn-outline btn-sm" href="#/gifts">View Gift Ideas (${gifts.length})</a>
          </div>
          ${
            announcements.length
              ? announcements.map((a) => `<div style="padding:0.55rem 0;border-bottom:1px solid var(--border);"><strong class="text-sm">${esc(a.title)}</strong><div class="text-xs text-muted">${esc(a.body)}</div></div>`).join("")
              : `<p class="text-sm text-muted">No announcements yet.</p>`
          }
        </div>
      </div>
      `
    );
    bindNavbar(navigate);
    document.getElementById("guest-dl-qr")?.addEventListener("click", () =>
      downloadAuthFile(guest.qr_download_url, `wedwise-qr-${guest.registration_id}.svg`)
    );
  };

  try {
    await render();
    const wid = state.wedding?.id;
    const uid = state.user?.uid || state.user?.id;
    if (wid && uid) {
      const refreshLive = () => {
        render().catch(() => {});
      };
      // Real-time listeners strictly scoped to this wedding & THIS guest's own documents
      subscribeQuery(
        (db, fs) => fs.doc(db, "weddings", wid, "guest_assignments", uid),
        () => {
          showToast("Your seating or check-in status updated live!");
          refreshLive();
        }
      );
      subscribeQuery((db, fs) => fs.doc(db, "weddings", wid, "guests", uid), refreshLive);
      subscribeQuery((db, fs) => fs.doc(db, "weddings", wid), refreshLive);
      subscribeQuery((db, fs) => fs.collection(db, "weddings", wid, "gifts"), refreshLive);
      subscribeQuery((db, fs) => fs.collection(db, "weddings", wid, "announcements"), refreshLive);
    }
  } catch (ex) {
    clearListeners();
    root.innerHTML = wrapGuestLayout("g-pass", `<div class="alert alert-error">${esc(ex.message)}</div>`);
    bindNavbar(navigate);
  }
}
