import { api } from "../api.js";
import { registerListener, subscribeQuery } from "../firebase.js";
import { bindNavbar, wrapOrganiserLayout } from "../layout.js";
import { state } from "../state.js";
import {
  buildDonutChart,
  copyText,
  esc,
  fmtDate,
  icons,
  showModal,
  showToast,
  statusBadge,
} from "../ui.js";

// ---------- 1. Reception Overview / Organiser Dashboard ----------
export async function renderReceptionOverview(root, navigate) {
  root.innerHTML = wrapOrganiserLayout("r-overview", `<div class="loading-box"><span class="spinner"></span> Loading wedding dashboard...</div>`);
  bindNavbar(navigate);
  const load = async () => {
    const data = await api.overview("reception");
    const { wedding, stats, audit } = data;
    state.wedding = wedding;

    const damageBanner = stats.open_damage_alerts > 0
      ? `<div class="alert alert-damage flex items-center justify-between flex-wrap gap-2">
           <div>${icons.alert} <strong>URGENT TABLE DAMAGE ALERT:</strong> ${stats.open_damage_alerts} table(s) need validated guest reassignment approval.</div>
           <a class="btn btn-danger btn-sm" href="#/reception/damage">Review & Approve Plan</a>
         </div>`
      : "";
    const overflowBanner = stats.overflow_seats > 0 || stats.pending_emergencies > 0
      ? `<div class="alert alert-warn flex items-center justify-between flex-wrap gap-2">
           <div>${icons.alert} <strong>OVERFLOW SEATING ALERT:</strong> ${stats.overflow_seats} extra seat(s) needed beyond active normal capacity.</div>
           <a class="btn btn-outline btn-sm" href="#/reception/emergency">Manage Emergency Tables</a>
         </div>`
      : "";

    const attDonut = buildDonutChart(
      [
        { color: "#2F855A", value: stats.arrived_guests },
        { color: "#DFC387", value: stats.not_arrived_guests },
      ],
      `${stats.total_registered_guests ? Math.round((stats.arrived_guests / stats.total_registered_guests) * 100) : 0}%`,
      "Arrived"
    );
    const seatDonut = buildDonutChart(
      [
        { color: "#718096", value: stats.occupied_seats },
        { color: "#2F855A", value: stats.available_seats },
        { color: "#2B6CB0", value: stats.wheelchair_required },
      ],
      `${stats.active_capacity ? Math.round((stats.occupied_seats / stats.active_capacity) * 100) : 0}%`,
      "Seated"
    );

    root.innerHTML = wrapOrganiserLayout(
      "r-overview",
      `
      <div class="page-head">
        <div>
          <span class="eyebrow">${icons.rings} Section 1 &middot; Reception Control Centre</span>
          <h1 class="mt-2">${esc(wedding.couple_names)} — ${esc(wedding.wedding_name)}</h1>
          <p>${fmtDate(wedding.reception_date)} at ${esc(wedding.reception_time)} &middot; ${esc(wedding.reception_venue)}</p>
        </div>
        <div class="flex gap-2 flex-wrap">
          <span class="wedding-code-pill">${esc(wedding.wedding_code)}</span>
          <button class="btn btn-outline btn-sm" id="copy-wcode">${icons.copy} Copy Code</button>
          <a class="btn btn-primary btn-sm" href="#/reception/allocate">${icons.spark} Run AI Seating</a>
        </div>
      </div>

      ${damageBanner}
      ${overflowBanner}

      <div class="grid-4 mb-3">
        <div class="kpi-card"><div class="kpi-label">Registered Guests</div><div class="kpi-value">${stats.total_registered_guests}</div><div class="kpi-sub">${stats.priority_guests} priority parties</div></div>
        <div class="kpi-card"><div class="kpi-label">Expected Attendees</div><div class="kpi-value">${stats.total_expected_attendees}</div><div class="kpi-sub">Active cap: ${stats.active_capacity}</div></div>
        <div class="kpi-card"><div class="kpi-label">Guests Arrived</div><div class="kpi-value" style="color:var(--seat-green);">${stats.arrived_guests}</div><div class="kpi-sub">${stats.arrived_heads} attendee(s) checked in</div></div>
        <div class="kpi-card"><div class="kpi-label">Not Arrived</div><div class="kpi-value" style="color:var(--gold-dark);">${stats.not_arrived_guests}</div><div class="kpi-sub">Pending entrance QR scan</div></div>
        <div class="kpi-card"><div class="kpi-label">Available Seats</div><div class="kpi-value" style="color:var(--seat-green);">${stats.available_seats}</div><div class="kpi-sub">Excl. damaged tables</div></div>
        <div class="kpi-card"><div class="kpi-label">Occupied Seats</div><div class="kpi-value">${stats.occupied_seats}</div><div class="kpi-sub">Confirmed physical seats</div></div>
        <div class="kpi-card"><div class="kpi-label">Wheelchair Spaces Req.</div><div class="kpi-value" style="color:var(--seat-blue);">${stats.wheelchair_required}</div><div class="kpi-sub">Of ${stats.wheelchair_capacity} reserved</div></div>
        <div class="kpi-card"><div class="kpi-label">Emergency Seats Avail.</div><div class="kpi-value">${stats.emergency_seats_available}</div><div class="kpi-sub">${stats.additional_guests} walk-in guest(s)</div></div>
      </div>

      <div class="grid-2 mb-3">
        <div class="card">
          <h3 style="font-size:1.15rem;" class="mb-2">Attendance Overview</h3>
          <div class="flex items-center gap-3 flex-wrap">
            ${attDonut}
            <div class="text-sm" style="display:grid;gap:0.4rem;">
              <div><span style="color:var(--seat-green);">●</span> Arrived: <strong>${stats.arrived_guests}</strong></div>
              <div><span style="color:var(--gold-light);">●</span> Not Arrived: <strong>${stats.not_arrived_guests}</strong></div>
              <div><span style="color:var(--blush-text);">●</span> Additional Walk-ins: <strong>${stats.additional_guests}</strong></div>
            </div>
          </div>
        </div>
        <div class="card">
          <h3 style="font-size:1.15rem;" class="mb-2">Capacity & Seating Balance</h3>
          <div class="flex items-center gap-3 flex-wrap">
            ${seatDonut}
            <div class="text-sm" style="display:grid;gap:0.4rem;">
              <div><span style="color:var(--seat-grey);">●</span> Occupied: <strong>${stats.occupied_seats}</strong></div>
              <div><span style="color:var(--seat-green);">●</span> Available: <strong>${stats.available_seats}</strong></div>
              <div><span style="color:var(--seat-blue);">●</span> Wheelchair Needed: <strong>${stats.wheelchair_required}</strong></div>
            </div>
          </div>
        </div>
      </div>

      <div class="card">
        <div class="flex items-center justify-between mb-2 flex-wrap gap-2">
          <h3 style="font-size:1.15rem;">Seating Change Audit Log</h3>
          <button class="btn btn-outline btn-sm" id="export-csv-ov">Export Guests CSV</button>
        </div>
        ${audit.map((a) => `<div class="flex items-center justify-between gap-2" style="padding:0.55rem 0;border-bottom:1px solid #EFE8DC;"><div><strong class="text-sm">${esc(a.action.replaceAll("_", " "))}</strong> <span class="badge badge-gold">${esc(a.event_type)}</span><div class="text-xs text-muted">${esc(a.details)}</div></div><span class="text-xs text-muted">${fmtDate(a.created_at)}</span></div>`).join("") || `<p class="text-sm text-muted">No changes recorded yet.</p>`}
      </div>
      `
    );
    bindNavbar(navigate);
    document.getElementById("copy-wcode")?.addEventListener("click", () => copyText(wedding.wedding_code, "Wedding Code copied"));
    document.getElementById("export-csv-ov")?.addEventListener("click", () => api.exportGuestsCsv().catch((e) => showToast(e.message, "error")));
  };
  try {
    await load();
    const wid = state.wedding?.id;
    if (wid) {
      const refresh = () => load().catch(() => {});
      subscribeQuery((db, fs) => fs.collection(db, "weddings", wid, "guests"), refresh);
      subscribeQuery((db, fs) => fs.collection(db, "weddings", wid, "tables"), refresh);
      subscribeQuery((db, fs) => fs.collection(db, "weddings", wid, "damage_alerts"), refresh);
      subscribeQuery((db, fs) => fs.collection(db, "weddings", wid, "emergency_requests"), refresh);
      subscribeQuery((db, fs) => fs.collection(db, "weddings", wid, "audit_logs"), refresh);
    }
  } catch (ex) {
    root.innerHTML = wrapOrganiserLayout("r-overview", `<div class="alert alert-error">${esc(ex.message)}</div>`);
    bindNavbar(navigate);
  }
}

// ---------- 2. Guest Management Table ----------
export async function renderGuestManagement(root, navigate) {
  root.innerHTML = wrapOrganiserLayout("r-guests", `<div class="loading-box"><span class="spinner"></span> Loading guest roster...</div>`);
  bindNavbar(navigate);

  const load = async (filters = {}) => {
    const { guests } = await api.listGuests({ event_type: "reception", ...filters });
    const rows = guests.length
      ? guests
          .map(
            (g) => `
            <tr>
              <td>
                <div class="font-semibold">${esc(g.full_name)} ${g.is_walk_in ? `<span class="badge badge-blush">Walk-in</span>` : ""}</div>
                <div class="text-xs text-muted">${esc(g.group_name || "Individual")} &middot; ${esc(g.food_preference)}</div>
              </td>
              <td><div class="text-xs font-semibold">${esc(g.invitation_id)}</div><div class="text-xs text-muted">${esc(g.registration_id)}</div></td>
              <td>${esc(g.phone)}</td>
              <td>${g.attending_count} <span class="text-xs text-muted">(${statusBadge(g.attendance_status)})</span></td>
              <td>${g.has_wheelchair ? `<span class="badge badge-blue">Yes (${g.wheelchair_count})</span>` : `<span class="text-xs text-muted">No</span>`}</td>
              <td>
                <select class="form-select prio-toggle" data-id="${esc(g.id)}" style="padding:0.32rem 0.5rem;font-size:0.82rem;width:auto;">
                  <option value="0" ${!g.priority_seating ? "selected" : ""}>No</option>
                  <option value="1" ${g.priority_seating ? "selected" : ""}>Yes (Front Row)</option>
                </select>
              </td>
              <td class="text-xs font-semibold">${esc(g.reception_assignment.summary)}</td>
              <td>
                <button class="btn btn-outline btn-sm edit-guest-btn" data-id="${esc(g.id)}">Edit</button>
              </td>
            </tr>
          `
          )
          .join("")
      : `<tr><td colspan="8" class="text-center text-muted" style="padding:2rem;">No guests match these filters.</td></tr>`;

    root.innerHTML = wrapOrganiserLayout(
      "r-guests",
      `
      <div class="page-head">
        <div>
          <span class="eyebrow">${icons.users} Guest Management</span>
          <h1 class="mt-2">Registered Guests & Priority Seating</h1>
          <p>Edit guest details, assign priority seating ("Should this guest receive priority seating?"), or cancel bookings to free seats.</p>
        </div>
        <div class="flex gap-2 flex-wrap">
          <button class="btn btn-outline btn-sm" id="export-csv-gm">Export CSV</button>
          <a class="btn btn-primary btn-sm" href="#/reception/allocate">${icons.spark} Re-Run AI Seating</a>
        </div>
      </div>

      <div class="card">
        <div class="filter-bar">
          <input class="form-input" id="gm-q" type="search" placeholder="Search name, guest ID, phone, or group..." value="${esc(filters.search || "")}" />
          <select class="form-select" id="gm-wc">
            <option value="All">Wheelchair: All</option>
            <option value="Yes" ${filters.wheelchair === "Yes" ? "selected" : ""}>Wheelchair: Yes</option>
            <option value="No" ${filters.wheelchair === "No" ? "selected" : ""}>Wheelchair: No</option>
          </select>
          <select class="form-select" id="gm-prio">
            <option value="All">Priority: All</option>
            <option value="Yes" ${filters.priority === "Yes" ? "selected" : ""}>Priority: Yes</option>
            <option value="No" ${filters.priority === "No" ? "selected" : ""}>Priority: No</option>
          </select>
          <select class="form-select" id="gm-sort">
            <option value="created_at" ${filters.sort === "created_at" ? "selected" : ""}>Sort: Newest</option>
            <option value="name" ${filters.sort === "name" ? "selected" : ""}>Sort: Name</option>
            <option value="attending" ${filters.sort === "attending" ? "selected" : ""}>Sort: Party Size</option>
            <option value="priority" ${filters.sort === "priority" ? "selected" : ""}>Sort: Priority</option>
          </select>
          <button class="btn btn-primary btn-sm" id="gm-go">Apply</button>
        </div>

        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Guest Name</th><th>Guest ID</th><th>Phone</th><th>Attendance</th>
                <th>Wheelchair</th><th>Priority?</th><th>Reception Table</th><th>Action</th>
              </tr>
            </thead>
            <tbody>${rows}</tbody>
          </table>
        </div>
      </div>
      `
    );
    bindNavbar(navigate);

    const apply = () =>
      load({
        search: document.getElementById("gm-q").value.trim(),
        wheelchair: document.getElementById("gm-wc").value,
        priority: document.getElementById("gm-prio").value,
        sort: document.getElementById("gm-sort").value,
      });

    document.getElementById("export-csv-gm")?.addEventListener("click", () => api.exportGuestsCsv().catch((e) => showToast(e.message, "error")));
    document.getElementById("gm-go")?.addEventListener("click", apply);
    document.getElementById("gm-q")?.addEventListener("keydown", (e) => { if (e.key === "Enter") apply(); });
    ["gm-wc", "gm-prio", "gm-sort"].forEach((id) => document.getElementById(id)?.addEventListener("change", apply));

    root.querySelectorAll(".prio-toggle").forEach((sel) => {
      sel.addEventListener("change", async (e) => {
        try {
          await api.updateGuest(e.target.dataset.id, { priority_seating: e.target.value === "1" });
          showToast("Priority updated — run AI Seating to apply front-row placement.");
        } catch (ex) {
          showToast(ex.message, "error");
        }
      });
    });

    root.querySelectorAll(".edit-guest-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const g = guests.find((x) => String(x.id) === btn.dataset.id);
        if (!g) return;
        showModal({
          title: `Edit Guest: ${g.full_name}`,
          confirmLabel: "Save Changes",
          bodyHtml: `
            <div class="form-row">
              <div class="form-group"><label class="form-label">Full Name</label><input class="form-input" id="eg-name" value="${esc(g.full_name)}" /></div>
              <div class="form-group"><label class="form-label">Phone</label><input class="form-input" id="eg-phone" value="${esc(g.phone)}" /></div>
            </div>
            <div class="form-row">
              <div class="form-group"><label class="form-label">People Attending</label><input class="form-input" id="eg-att" type="number" min="1" value="${g.attending_count}" /></div>
              <div class="form-group"><label class="form-label">Family Group</label><input class="form-input" id="eg-grp" value="${esc(g.group_name)}" /></div>
            </div>
            <div class="form-row">
              <div class="form-group">
                <label class="form-label">Should this guest receive priority seating?</label>
                <select class="form-select" id="eg-prio"><option value="0" ${!g.priority_seating ? "selected" : ""}>No</option><option value="1" ${g.priority_seating ? "selected" : ""}>Yes</option></select>
              </div>
              <div class="form-group">
                <label class="form-label">Wheelchair Users</label>
                <input class="form-input" id="eg-wc" type="number" min="0" value="${g.wheelchair_count}" />
              </div>
            </div>
            <div class="form-group">
              <label class="flex items-center gap-1" style="cursor:pointer;color:var(--seat-red);font-weight:600;">
                <input type="checkbox" id="eg-cancel" ${g.cancelled ? "checked" : ""} /> Mark as Cancelled (releases assigned seats)
              </label>
            </div>
          `,
          onConfirm: async () => {
            const wc = Number(document.getElementById("eg-wc").value) || 0;
            try {
              await api.updateGuest(g.id, {
                full_name: document.getElementById("eg-name").value.trim(),
                phone: document.getElementById("eg-phone").value.trim(),
                attending_count: Number(document.getElementById("eg-att").value),
                group_name: document.getElementById("eg-grp").value.trim(),
                priority_seating: document.getElementById("eg-prio").value === "1",
                has_wheelchair: wc > 0,
                wheelchair_count: wc,
                cancelled: document.getElementById("eg-cancel").checked,
              });
              showToast("Guest details updated.");
              await apply();
              return true;
            } catch (ex) {
              showToast(ex.message, "error");
              return false;
            }
          },
        });
      });
    });
  };

  try {
    await load();
    const wid = state.wedding?.id;
    if (wid) {
      const refresh = () => load({
        search: document.getElementById("gm-q")?.value.trim() || "",
        wheelchair: document.getElementById("gm-wc")?.value || "All",
        priority: document.getElementById("gm-prio")?.value || "All",
        sort: document.getElementById("gm-sort")?.value || "created_at",
      }).catch(() => {});
      subscribeQuery((db, fs) => fs.collection(db, "weddings", wid, "guests"), refresh);
      subscribeQuery((db, fs) => fs.collection(db, "weddings", wid, "seat_assignments"), refresh);
    }
  } catch (ex) {
    root.innerHTML = wrapOrganiserLayout("r-guests", `<div class="alert alert-error">${esc(ex.message)}</div>`);
    bindNavbar(navigate);
  }
}

// ---------- 3. AI Seating Allocation ----------
export async function renderAIAllocation(root, navigate) {
  root.innerHTML = wrapOrganiserLayout(
    "r-allocate",
    `
    <div class="page-head">
      <div>
        <span class="eyebrow">${icons.spark} Constraint Optimisation Engine</span>
        <h1 class="mt-2">AI-Powered Smart Seating Allocation</h1>
        <p>Enforces strict table capacity, zero duplicate seats, reserved wheelchair spaces, priority front rows, and family grouping independently for Reception and Marriage.</p>
      </div>
    </div>

    <div class="grid-2 mb-3">
      <div class="card card-gold">
        <h3 style="font-size:1.2rem;">Reception Seating Allocation</h3>
        <p class="text-sm text-muted mt-1">Allocates guests into Reception hall tables while reserving accessible & priority seats.</p>
        <div class="flex gap-2 flex-wrap mt-3">
          <button class="btn btn-primary run-ai" data-ev="reception" data-preserve="1">${icons.spark} Allocate New Guests (Keep Existing)</button>
          <button class="btn btn-outline run-ai" data-ev="reception" data-preserve="0">Full Fresh Re-Optimise</button>
        </div>
      </div>
      <div class="card card-blush">
        <h3 style="font-size:1.2rem;">Marriage Ceremony Allocation</h3>
        <p class="text-sm text-muted mt-1">Separately configured seating layout for the marriage mandapam & ceremony venue.</p>
        <div class="flex gap-2 flex-wrap mt-3">
          <button class="btn btn-primary run-ai" data-ev="marriage" data-preserve="1">${icons.spark} Allocate New Guests (Keep Existing)</button>
          <button class="btn btn-outline run-ai" data-ev="marriage" data-preserve="0">Full Fresh Re-Optimise</button>
        </div>
      </div>
    </div>

    <div id="ai-output"></div>
    `
  );
  bindNavbar(navigate);

  root.querySelectorAll(".run-ai").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const evType = btn.dataset.ev;
      const preserve = btn.dataset.preserve === "1";
      const out = document.getElementById("ai-output");
      out.innerHTML = `<div class="loading-box"><span class="spinner"></span> Running constraint solver for ${esc(evType)}...</div>`;
      try {
        const res = await api.runAllocate({ event_type: evType, preserve_existing: preserve });
        const conflictHtml = res.conflicts.length
          ? `<div class="alert alert-warn mt-2"><div><strong>Conflicts / Overflow Detected:</strong><ul style="margin:0.4rem 0 0 1.2rem;">${res.conflicts.map((c) => `<li><strong>${esc(c.guest_name)}</strong>: ${esc(c.reason)} (Missing ${c.missing_regular_seats} regular, ${c.missing_wheelchair_spaces} wheelchair)</li>`).join("")}</ul></div></div>`
          : `<div class="alert alert-success mt-2">Zero conflicts! Every active attendee fits within table capacity and accessibility constraints.</div>`;
        out.innerHTML = `
          <div class="card">
            <h3 style="font-size:1.2rem;">Allocation Report — ${esc(evType.toUpperCase())}</h3>
            <div class="grid-3 mt-2">
              <div class="kpi-card"><div class="kpi-label">Guests Placed</div><div class="kpi-value">${res.assigned_guests}</div></div>
              <div class="kpi-card"><div class="kpi-label">Seats Assigned</div><div class="kpi-value">${res.assigned_seats}</div></div>
              <div class="kpi-card"><div class="kpi-label">Overflow Seats</div><div class="kpi-value" style="color:${res.overflow_seats ? "var(--seat-red)" : "var(--seat-green)"};">${res.overflow_seats}</div></div>
            </div>
            ${conflictHtml}
            <div class="flex gap-2 mt-3 flex-wrap">
              <a class="btn btn-primary btn-sm" href="#/${evType}/map">Open Interactive Seating Map</a>
              ${res.overflow_seats > 0 ? `<a class="btn btn-danger btn-sm" href="#/reception/emergency">Approve Emergency Tables</a>` : ""}
            </div>
          </div>
        `;
        showToast(`AI allocation completed for ${evType}!`);
      } catch (ex) {
        out.innerHTML = `<div class="alert alert-error">${esc(ex.message)}</div>`;
      }
    });
  });
}

// ---------- 4. Live Interactive Seating Map (Reception OR Marriage) ----------
export async function renderSeatingMap(root, eventType, navigate) {
  const activeKey = eventType === "marriage" ? "m-map" : "r-map";
  root.innerHTML = wrapOrganiserLayout(activeKey, `<div class="loading-box"><span class="spinner"></span> Rendering ${esc(eventType)} floor plan...</div>`);
  bindNavbar(navigate);

  const load = async () => {
    const data = await api.getSeatingMap(eventType);
    const { tables, unassigned_guests } = data;

    const unassignedHtml = unassigned_guests.length
      ? `<div class="card card-blush mb-3">
           <div class="font-semibold text-sm mb-2">Unassigned Guests (Drag onto an available table below)</div>
           <div class="flex flex-wrap gap-2">
             ${unassigned_guests.map((u) => `<div class="draggable-guest" draggable="true" data-gid="${esc(u.id)}"><span><strong>${esc(u.full_name)}</strong> (${u.attending_count})</span>${u.has_wheelchair ? `<span class="badge badge-blue">WC</span>` : ""}${u.priority_seating ? `<span class="badge badge-gold">P</span>` : ""}</div>`).join("")}
           </div>
         </div>`
      : "";

    const tablesHtml = tables
      .map((t) => {
        const cls = t.condition_status !== "Available" && t.condition_status !== "Occupied"
          ? "t-damaged"
          : t.is_emergency
          ? "t-emergency"
          : t.is_priority_zone
          ? "t-priority"
          : t.wheelchair_capacity > 0
          ? "t-wheelchair"
          : "t-available";
        const seatsHtml = t.seats
          .map((s) => `<div class="seat-chip seat-${esc(s.status)}" title="Seat ${s.seat_number}: ${esc(s.guest_name || s.status)}">${s.is_wheelchair_seat || s.status === "WheelchairReserved" ? "♿" : s.seat_number}</div>`)
          .join("");
        return `
          <div class="floor-table-card ${cls}" data-tid="${esc(t.id)}">
            <div class="flex items-center justify-between gap-1">
              <strong style="font-family:var(--font-serif);font-size:1.06rem;">${esc(t.table_code)}</strong>
              ${t.is_emergency ? `<span class="badge badge-gold">${t.emergency_approved ? "Emg. Active" : "Emg. Locked"}</span>` : statusBadge(t.condition_status)}
            </div>
            <div class="text-xs text-muted">${esc(t.label)}</div>
            <div class="seat-ring">${seatsHtml}</div>
            <div class="flex items-center justify-between text-xs text-muted">
              <span>${t.occupied_count}/${t.capacity} seats</span>
              <span>${t.wheelchair_capacity ? `♿ ${t.wheelchair_capacity} WC` : esc(t.row_group)}</span>
            </div>
          </div>
        `;
      })
      .join("");

    root.innerHTML = wrapOrganiserLayout(
      activeKey,
      `
      <div class="page-head">
        <div>
          <span class="eyebrow">${icons.map} ${eventType === "marriage" ? "Section 2 · Marriage" : "Section 1 · Reception"}</span>
          <h1 class="mt-2">Interactive ${eventType === "marriage" ? "Marriage" : "Reception"} Seating Chart</h1>
          <p>Click any table to inspect assigned guests or drag guest chips onto tables to move them with live validation.</p>
        </div>
        <a class="btn btn-primary btn-sm" href="#/reception/allocate">${icons.spark} AI Re-Optimise</a>
      </div>

      <div class="legend">
        <span class="legend-item"><span class="legend-dot" style="background:var(--seat-green);"></span> Available</span>
        <span class="legend-item"><span class="legend-dot" style="background:var(--seat-gold);"></span> Priority</span>
        <span class="legend-item"><span class="legend-dot" style="background:var(--seat-blue);"></span> Wheelchair Accessible</span>
        <span class="legend-item"><span class="legend-dot" style="background:var(--seat-red);"></span> Damaged / Unavailable</span>
        <span class="legend-item"><span class="legend-dot" style="background:var(--seat-grey);"></span> Occupied</span>
      </div>

      ${unassignedHtml}

      <div class="floor-plan-stage">
        <div class="stage-banner">${eventType === "marriage" ? "Sacred Mandapam & Main Stage" : "Couple's Grand Stage & Welcome Entrance"}</div>
        <div class="tables-grid">${tablesHtml}</div>
      </div>
      `
    );
    bindNavbar(navigate);

    // Drag & Drop handlers
    let draggedGuestId = null;
    root.querySelectorAll(".draggable-guest").forEach((chip) => {
      chip.addEventListener("dragstart", (e) => {
        draggedGuestId = chip.dataset.gid;
        e.dataTransfer.setData("text/plain", String(draggedGuestId));
      });
    });

    root.querySelectorAll(".floor-table-card").forEach((card) => {
      const tid = card.dataset.tid;
      card.addEventListener("dragover", (e) => {
        e.preventDefault();
        card.classList.add("drag-over");
      });
      card.addEventListener("dragleave", () => card.classList.remove("drag-over"));
      card.addEventListener("drop", async (e) => {
        e.preventDefault();
        card.classList.remove("drag-over");
        const gid = e.dataTransfer.getData("text/plain") || draggedGuestId;
        if (!gid) return;
        try {
          const res = await api.moveGuest({ event_type: eventType, guest_id: gid, target_table_id: tid });
          showToast(`Moved to ${res.table_code} (Seats ${res.seats.join(", ")})`);
          await load();
        } catch (ex) {
          showToast(ex.message, "error");
        }
      });

      card.addEventListener("click", () => {
        const t = tables.find((x) => String(x.id) === tid);
        if (!t) return;
        const seatedMap = {};
        t.seats.filter((s) => s.guest_id).forEach((s) => {
          if (!seatedMap[s.guest_id]) seatedMap[s.guest_id] = { name: s.guest_name, reg: s.registration_id, group: s.group_name, arrived: s.arrived, seats: [] };
          seatedMap[s.guest_id].seats.push(s.seat_number);
        });
        const guestList = Object.entries(seatedMap);
        const targetOptions = tables.filter((x) => x.id !== t.id && ["Available", "Occupied"].includes(x.condition_status) && (!x.is_emergency || x.emergency_approved));
        showModal({
          title: `${t.table_code} — ${t.label}`,
          bodyHtml: `
            <div class="flex gap-2 flex-wrap mb-2">
              ${statusBadge(t.condition_status)}
              <span class="badge badge-grey">${t.occupied_count}/${t.capacity} Seats</span>
              <span class="badge badge-blue">${t.wheelchair_capacity} Wheelchair Space(s)</span>
            </div>
            ${
              guestList.length
                ? guestList.map(([gid, info]) => `
                    <div class="flex items-center justify-between gap-2" style="padding:0.55rem 0;border-bottom:1px solid #EFE8DC;">
                      <div>
                        <strong>${esc(info.name)}</strong> ${info.arrived ? `<span class="badge badge-green">Arrived</span>` : ""}
                        <div class="text-xs text-muted">Seats ${info.seats.join(", ")} &middot; ${esc(info.reg)}</div>
                      </div>
                      <select class="form-select move-sel" data-gid="${esc(gid)}" style="width:auto;padding:0.3rem 0.5rem;font-size:0.78rem;">
                        <option value="">Move to...</option>
                        ${targetOptions.map((o) => `<option value="${esc(o.id)}">${esc(o.table_code)} (${o.free_count} free)</option>`).join("")}
                      </select>
                    </div>
                  `).join("")
                : `<p class="text-muted">No guests assigned to this table yet.</p>`
            }
          `,
        });
        document.querySelectorAll(".move-sel").forEach((s) => {
          s.addEventListener("change", async (e) => {
            if (!e.target.value) return;
            try {
              await api.moveGuest({ event_type: eventType, guest_id: e.target.dataset.gid, target_table_id: e.target.value });
              showToast("Guest moved with validated capacity!");
              document.getElementById("modal-root").innerHTML = "";
              await load();
            } catch (ex) {
              showToast(ex.message, "error");
              e.target.value = "";
            }
          });
        });
      });
    });
  };

  try {
    await load();
    const wid = state.wedding?.id;
    if (wid) {
      const refresh = () => load().catch(() => {});
      subscribeQuery((db, fs) => fs.collection(db, "weddings", wid, "tables"), refresh);
      subscribeQuery((db, fs) => fs.collection(db, "weddings", wid, "seat_assignments"), refresh);
      subscribeQuery((db, fs) => fs.collection(db, "weddings", wid, "guests"), refresh);
    }
  } catch (ex) {
    root.innerHTML = wrapOrganiserLayout(activeKey, `<div class="alert alert-error">${esc(ex.message)}</div>`);
    bindNavbar(navigate);
  }
}

// ---------- 5. QR Code Scanning & Manual Check-In ----------
export function renderCheckInPage(root, navigate) {
  let stream = null;
  const stopCam = () => {
    if (stream) {
      stream.getTracks().forEach((t) => t.stop());
      stream = null;
    }
  };
  registerListener(stopCam);

  root.innerHTML = wrapOrganiserLayout(
    "r-checkin",
    `
    <div class="page-head">
      <div>
        <span class="eyebrow">${icons.qr} Reception Entrance Desk</span>
        <h1 class="mt-2">QR Code Check-In & Manual Search</h1>
        <p>Scan a guest's QR pass or search manually if their code is lost. Duplicate check-ins are automatically blocked.</p>
      </div>
      <select class="form-select" id="ci-event" style="width:auto;">
        <option value="reception">Check-In For: Reception</option>
        <option value="marriage">Check-In For: Marriage</option>
      </select>
    </div>

    <div class="grid-2">
      <div class="card card-gold">
        <h3 style="font-size:1.18rem;" class="mb-2">Scan Guest QR Code</h3>
        <div class="qr-scanner-box" id="cam-box">
          <div class="text-center text-muted text-sm" id="cam-msg">Camera scanner ready (or paste QR payload below).</div>
        </div>
        <div class="flex gap-2 mt-2">
          <button class="btn btn-outline btn-sm" id="start-cam-btn">Start Camera Scanner</button>
          <button class="btn btn-outline btn-sm" id="stop-cam-btn" style="display:none;">Stop Camera</button>
        </div>
        <form id="qr-form" class="mt-3">
          <div class="form-group">
            <label class="form-label" for="qr-input">QR Payload / Registration ID</label>
            <div class="input-inline">
              <input class="form-input" id="qr-input" placeholder="e.g. WWG-2026-10003 or WW|...|..." />
              <button class="btn btn-primary" type="submit">Verify & Check In</button>
            </div>
          </div>
        </form>
        <div id="ci-result" class="mt-2"></div>
      </div>

      <div class="card">
        <div class="flex items-center justify-between gap-2 mb-2">
          <h3 style="font-size:1.18rem;">Manual Guest Registration Lookup</h3>
          <span class="badge badge-green" id="ci-live-count">Syncing...</span>
        </div>
        <p class="text-xs text-muted mb-2">If QR code is lost, search by guest name, Invitation ID, or mobile number.</p>
        <div class="input-inline">
          <input class="form-input" id="man-q" placeholder="Search name, INV-103, or mobile..." />
          <button class="btn btn-dark" id="man-go">Search</button>
        </div>
        <div id="man-results" class="mt-3"></div>
      </div>
    </div>
    `
  );
  bindNavbar(navigate);

  const showResult = (html) => { document.getElementById("ci-result").innerHTML = html; };
  const doCheckIn = async (payload) => {
    const evType = document.getElementById("ci-event").value;
    try {
      const res = await api.checkin({ qr_payload: payload, event_type: evType });
      showResult(`<div class="alert alert-success"><div><strong>✓ CHECKED IN — ${esc(res.guest.full_name)}</strong><br/>Assigned Table: <strong>${esc(res.assignment.summary)}</strong><br/>Party size: ${res.guest.attending_count} attendee(s)</div></div>`);
      showToast(`${res.guest.full_name} marked as ARRIVED!`);
    } catch (ex) {
      const extra = ex.data?.assignment?.summary ? `<br/>Assigned Table: <strong>${esc(ex.data.assignment.summary)}</strong>` : "";
      showResult(`<div class="alert alert-error"><div>${esc(ex.message)}${extra}</div></div>`);
      showToast(ex.message, "error");
    }
  };

  document.getElementById("qr-form")?.addEventListener("submit", (e) => {
    e.preventDefault();
    doCheckIn(document.getElementById("qr-input").value.trim());
  });

  document.getElementById("start-cam-btn")?.addEventListener("click", async () => {
    if (!("BarcodeDetector" in window)) {
      document.getElementById("cam-msg").textContent = "Live camera QR decoding requires Chrome/Edge BarcodeDetector. Please use the Registration ID / QR input box below.";
      return;
    }
    try {
      stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } });
      const box = document.getElementById("cam-box");
      box.innerHTML = `<video id="qr-video" autoplay playsinline></video>`;
      const video = document.getElementById("qr-video");
      video.srcObject = stream;
      document.getElementById("stop-cam-btn").style.display = "inline-flex";
      const detector = new window.BarcodeDetector({ formats: ["qr_code"] });
      const loop = async () => {
        if (!stream) return;
        try {
          const codes = await detector.detect(video);
          if (codes.length) {
            const val = codes[0].rawValue;
            document.getElementById("qr-input").value = val;
            stopCam();
            await doCheckIn(val);
            return;
          }
        } catch { /* ignore frame error */ }
        requestAnimationFrame(loop);
      };
      requestAnimationFrame(loop);
    } catch {
      document.getElementById("cam-msg").textContent = "Camera permission unavailable. Use the manual lookup or Registration ID input.";
    }
  });
  document.getElementById("stop-cam-btn")?.addEventListener("click", () => {
    stopCam();
    document.getElementById("stop-cam-btn").style.display = "none";
  });

  const runSearch = async () => {
    const q = document.getElementById("man-q").value.trim();
    const evType = document.getElementById("ci-event").value;
    const out = document.getElementById("man-results");
    if (q.length < 2) { out.innerHTML = `<p class="text-xs text-muted">Enter at least 2 characters.</p>`; return; }
    const res = await api.checkinSearch(q, evType);
    out.innerHTML = res.results.length
      ? res.results.map((g) => `
          <div class="flex items-center justify-between gap-2" style="padding:0.65rem 0;border-bottom:1px solid #EFE8DC;">
            <div>
              <strong>${esc(g.full_name)}</strong> (${esc(g.invitation_id)})
              <div class="text-xs text-muted">${esc(g.phone)} &middot; ${esc(g.assignment.summary)}</div>
            </div>
            <button class="btn btn-primary btn-sm manual-ci-btn" data-reg="${esc(g.registration_id)}">Check In</button>
          </div>
        `).join("")
      : `<p class="text-sm text-muted">No guests found.</p>`;
    out.querySelectorAll(".manual-ci-btn").forEach((b) => {
      b.addEventListener("click", () => doCheckIn(b.dataset.reg));
    });
  };
  document.getElementById("man-go")?.addEventListener("click", runSearch);
  document.getElementById("man-q")?.addEventListener("keydown", (e) => { if (e.key === "Enter") runSearch(); });

  const refreshLiveCheckinStats = async () => {
    const badge = document.getElementById("ci-live-count");
    if (!badge) return;
    try {
      const evType = document.getElementById("ci-event")?.value || "reception";
      const ov = await api.overview(evType);
      badge.textContent = `${ov.stats.arrived_guests}/${ov.stats.total_registered_guests} Arrived`;
    } catch {
      badge.textContent = "Live";
    }
  };
  document.getElementById("ci-event")?.addEventListener("change", () => {
    refreshLiveCheckinStats();
    if ((document.getElementById("man-q")?.value.trim() || "").length >= 2) runSearch();
  });
  refreshLiveCheckinStats();
  const wid = state.wedding?.id;
  if (wid) {
    subscribeQuery((db, fs) => fs.collection(db, "weddings", wid, "guests"), () => {
      refreshLiveCheckinStats();
      if ((document.getElementById("man-q")?.value.trim() || "").length >= 2) runSearch();
    });
    subscribeQuery((db, fs) => fs.collection(db, "weddings", wid, "seat_assignments"), () => {
      if ((document.getElementById("man-q")?.value.trim() || "").length >= 2) runSearch();
    });
  }
}

// ---------- 6. Emergency & Overflow Seating ----------
export async function renderEmergencyPage(root, navigate) {
  root.innerHTML = wrapOrganiserLayout("r-emergency", `<div class="loading-box"><span class="spinner"></span> Checking venue capacity & overflow...</div>`);
  bindNavbar(navigate);

  const load = async () => {
    const data = await api.getEmergencies("reception");
    const { stats, requests, emergency_tables } = data;
    root.innerHTML = wrapOrganiserLayout(
      "r-emergency",
      `
      <div class="page-head">
        <div>
          <span class="eyebrow">${icons.alert} Capacity Protection</span>
          <h1 class="mt-2">Overflow & Emergency Seating Management</h1>
          <p>Approve or reject suggested reserve tables. Walk-in surges never exceed real physical capacity.</p>
        </div>
      </div>

      ${stats.overflow_seats > 0 ? `<div class="alert alert-damage">${icons.alert} <strong>Overflow Detected:</strong> Expected attendees (${stats.total_expected_attendees}) exceed active normal capacity (${stats.active_capacity}) by <strong>${stats.overflow_seats} seat(s)</strong>.</div>` : `<div class="alert alert-success">Normal seating capacity covers all ${stats.total_expected_attendees} expected attendees (${stats.available_seats} vacant seats available).</div>`}

      <div class="grid-2 mb-3">
        <div class="card card-blush">
          <h3 style="font-size:1.15rem;" class="mb-2">Register Unexpected Walk-In Guest</h3>
          <form id="walkin-form">
            <div class="form-row">
              <div class="form-group"><label class="form-label">Guest Name</label><input class="form-input" id="wi-name" required placeholder="e.g. Suresh & Family" /></div>
              <div class="form-group"><label class="form-label">Phone</label><input class="form-input" id="wi-phone" placeholder="Mobile number" /></div>
            </div>
            <div class="form-row">
              <div class="form-group"><label class="form-label">Attendees</label><input class="form-input" id="wi-att" type="number" min="1" value="6" /></div>
              <div class="form-group"><label class="form-label">Wheelchair Users</label><input class="form-input" id="wi-wc" type="number" min="0" value="0" /></div>
            </div>
            <button class="btn btn-primary" type="submit">Add Walk-In & Recalculate</button>
          </form>
        </div>

        <div class="card">
          <h3 style="font-size:1.15rem;" class="mb-2">Reserve Emergency Tables</h3>
          ${emergency_tables.map((t) => `
            <div class="flex items-center justify-between gap-2" style="padding:0.65rem 0;border-bottom:1px solid #EFE8DC;">
              <div><strong>${esc(t.table_code)}</strong> — ${t.capacity} seats <div class="text-xs text-muted">${esc(t.condition_note)}</div></div>
              <div class="flex gap-1">
                ${t.emergency_approved ? `<span class="badge badge-green">Approved</span>` : `<button class="btn btn-success btn-sm app-em" data-tid="${esc(t.id)}">Approve</button><button class="btn btn-danger btn-sm rej-em" data-tid="${esc(t.id)}">Reject</button>`}
              </div>
            </div>
          `).join("") || `<p class="text-sm text-muted">No emergency tables configured.</p>`}
        </div>
      </div>

      ${requests.length ? `<div class="card"><h3 style="font-size:1.15rem;" class="mb-2">Overflow Approval Requests</h3>${requests.map((r) => `<div class="flex items-center justify-between gap-2" style="padding:0.6rem 0;border-bottom:1px solid #EFE8DC;"><div><strong>${esc(r.table_code)}</strong> (${r.capacity} seats) ${statusBadge(r.status)}<div class="text-xs text-muted">${esc(r.requested_reason)}</div></div>${r.status === "Pending" ? `<div class="flex gap-1"><button class="btn btn-success btn-sm app-req" data-rid="${esc(r.id)}">Approve</button><button class="btn btn-danger btn-sm rej-req" data-rid="${esc(r.id)}">Reject</button></div>` : ""}</div>`).join("")}</div>` : ""}
      `
    );
    bindNavbar(navigate);

    document.getElementById("walkin-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const wc = Number(document.getElementById("wi-wc").value) || 0;
      try {
        const res = await api.addWalkIn({
          full_name: document.getElementById("wi-name").value.trim(),
          phone: document.getElementById("wi-phone").value.trim() || "9000000000",
          attending_count: Number(document.getElementById("wi-att").value),
          has_wheelchair: wc > 0,
          wheelchair_count: wc,
          event_type: "reception",
        });
        showToast(res.allocation.overflow_seats > 0 ? `Added! Overflow detected (${res.allocation.overflow_seats} seats needed).` : "Walk-in guest seated!");
        await load();
      } catch (ex) { showToast(ex.message, "error"); }
    });
    root.querySelectorAll(".app-em").forEach((b) => b.addEventListener("click", async () => {
      try { await api.approveEmergency({ table_id: b.dataset.tid, event_type: "reception" }); showToast("Emergency table approved & overflow seated!"); await load(); }
      catch (ex) { showToast(ex.message, "error"); }
    }));
    root.querySelectorAll(".rej-em").forEach((b) => b.addEventListener("click", async () => {
      try { await api.rejectEmergency({ table_id: b.dataset.tid, event_type: "reception" }); showToast("Emergency table rejected."); await load(); }
      catch (ex) { showToast(ex.message, "error"); }
    }));
    root.querySelectorAll(".app-req").forEach((b) => b.addEventListener("click", async () => {
      try { await api.approveEmergency({ request_id: b.dataset.rid }); showToast("Request approved & guests seated!"); await load(); }
      catch (ex) { showToast(ex.message, "error"); }
    }));
    root.querySelectorAll(".rej-req").forEach((b) => b.addEventListener("click", async () => {
      try { await api.rejectEmergency({ request_id: b.dataset.rid }); showToast("Request rejected."); await load(); }
      catch (ex) { showToast(ex.message, "error"); }
    }));
  };

  try {
    await load();
    const wid = state.wedding?.id;
    if (wid) {
      const refresh = () => load().catch(() => {});
      subscribeQuery((db, fs) => fs.collection(db, "weddings", wid, "emergency_requests"), refresh);
      subscribeQuery((db, fs) => fs.collection(db, "weddings", wid, "tables"), refresh);
      subscribeQuery((db, fs) => fs.collection(db, "weddings", wid, "guests"), refresh);
    }
  } catch (ex) {
    root.innerHTML = wrapOrganiserLayout("r-emergency", `<div class="alert alert-error">${esc(ex.message)}</div>`);
    bindNavbar(navigate);
  }
}

// ---------- 7. Physical Table Damage Alerts ----------
export async function renderDamageAlertsPage(root, navigate) {
  root.innerHTML = wrapOrganiserLayout("r-damage", `<div class="loading-box"><span class="spinner"></span> Loading table conditions...</div>`);
  bindNavbar(navigate);

  const load = async () => {
    const data = await api.getDamageAlerts("reception");
    root.innerHTML = wrapOrganiserLayout(
      "r-damage",
      `
      <div class="page-head">
        <div>
          <span class="eyebrow">${icons.alert} Safety & Facility Monitoring</span>
          <h1 class="mt-2">Physical Table Damage Alerts</h1>
          <p>Guests are never automatically moved until you validate and approve the replacement seating plan.</p>
        </div>
      </div>

      ${data.alerts.filter((a) => a.status === "Open").map((a) => `
        <div class="alert alert-damage" style="flex-direction:column;">
          <div class="flex items-center justify-between flex-wrap gap-2" style="width:100%;">
            <strong>🚨 RED ALERT: ${esc(a.table_code)} (${esc(a.condition_status)}) — ${a.affected_guests_count} Guest Group(s) Affected</strong>
            <button class="btn btn-danger btn-sm app-dmg" data-aid="${esc(a.id)}">Approve Validated Reassignment</button>
          </div>
          <div class="text-xs">${esc(a.issue_note)}</div>
          <div class="text-xs mt-1">
            ${a.proposed_plan.map((p) => `<div>• <strong>${esc(p.guest_name)}</strong>: Seat ${p.from_seat} → <strong>${esc(p.to_table_code)}</strong> ${p.to_seat ? `(Seat ${p.to_seat})` : ""} ${p.validated ? "✓" : "⚠ Needs Emergency Table"}</div>`).join("") || "No guests assigned to this table."}
          </div>
        </div>
      `).join("")}

      <div class="card">
        <h3 style="font-size:1.15rem;" class="mb-2">Update Physical Table Condition</h3>
        <div class="table-wrap">
          <table>
            <thead><tr><th>Table</th><th>Capacity</th><th>Current Status</th><th>Change Condition</th></tr></thead>
            <tbody>
              ${data.tables.map((t) => `
                <tr>
                  <td><strong>${esc(t.table_code)}</strong><div class="text-xs text-muted">${esc(t.label)}</div></td>
                  <td>${t.capacity} seats</td>
                  <td>${statusBadge(t.condition_status)}</td>
                  <td>
                    <div class="flex gap-1">
                      <select class="form-select cond-sel" data-tid="${esc(t.id)}" style="width:auto;padding:0.35rem 0.55rem;font-size:0.82rem;">
                        ${["Available", "Occupied", "Damaged", "Under Maintenance", "Unavailable"].map((c) => `<option ${t.condition_status === c ? "selected" : ""}>${c}</option>`).join("")}
                      </select>
                      <button class="btn btn-outline btn-sm save-cond" data-tid="${esc(t.id)}">Update</button>
                    </div>
                  </td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      </div>
      `
    );
    bindNavbar(navigate);

    root.querySelectorAll(".save-cond").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const tid = btn.dataset.tid;
        const cond = root.querySelector(`.cond-sel[data-tid="${CSS.escape(tid)}"]`).value;
        try {
          const res = await api.setTableCondition({ table_id: tid, condition_status: cond, condition_note: `Marked ${cond} from monitoring panel` });
          showToast(res.alert ? `Red alert created — ${res.alert.affected_guests_count} guest group(s) awaiting reassignment approval.` : `Table status updated to ${cond}.`, res.alert ? "error" : "success");
          await load();
        } catch (ex) { showToast(ex.message, "error"); }
      });
    });

    root.querySelectorAll(".app-dmg").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          const res = await api.approveDamagePlan({ alert_id: btn.dataset.aid });
          showToast(`Approved! Moved ${res.moved_seats} seat(s) safely.`);
          await load();
        } catch (ex) { showToast(ex.message, "error"); }
      });
    });
  };

  try {
    await load();
    const wid = state.wedding?.id;
    if (wid) {
      const refresh = () => load().catch(() => {});
      subscribeQuery((db, fs) => fs.collection(db, "weddings", wid, "damage_alerts"), refresh);
      subscribeQuery((db, fs) => fs.collection(db, "weddings", wid, "tables"), refresh);
    }
  } catch (ex) {
    root.innerHTML = wrapOrganiserLayout("r-damage", `<div class="alert alert-error">${esc(ex.message)}</div>`);
    bindNavbar(navigate);
  }
}

// ---------- 8. Marriage Event Details & Venue Editor ----------
export async function renderMarriageDetails(root, navigate) {
  root.innerHTML = wrapOrganiserLayout("m-overview", `<div class="loading-box"><span class="spinner"></span> Loading marriage event details...</div>`);
  bindNavbar(navigate);
  try {
    const data = await api.overview("marriage");
    const { wedding, marriage_stats } = data;
    root.innerHTML = wrapOrganiserLayout(
      "m-overview",
      `
      <div class="page-head">
        <div>
          <span class="eyebrow">${icons.calendar} Section 2 &middot; Marriage Ceremony</span>
          <h1 class="mt-2">Marriage Details & Venue Configuration</h1>
          <p>Separately managed from the Reception because ceremony timing, venues, and family layouts differ.</p>
        </div>
        <a class="btn btn-primary btn-sm" href="#/marriage/map">${icons.map} Open Marriage Seating Chart</a>
      </div>

      <div class="grid-3 mb-3" id="marriage-kpi-grid">
        <div class="kpi-card"><div class="kpi-label">Marriage Capacity</div><div class="kpi-value">${marriage_stats.active_capacity}</div><div class="kpi-sub">${marriage_stats.occupied_seats} seated</div></div>
        <div class="kpi-card"><div class="kpi-label">Ceremony Arrived</div><div class="kpi-value" style="color:var(--seat-green);">${marriage_stats.arrived_guests}</div><div class="kpi-sub">${marriage_stats.not_arrived_guests} pending</div></div>
        <div class="kpi-card"><div class="kpi-label">Wheelchair Reserved</div><div class="kpi-value" style="color:var(--seat-blue);">${marriage_stats.wheelchair_required}</div><div class="kpi-sub">Of ${marriage_stats.wheelchair_capacity} spaces</div></div>
      </div>

      <div class="card card-blush">
        <h3 style="font-size:1.18rem;" class="mb-2">Edit Wedding & Venue Details</h3>
        <form id="wed-form">
          <div class="form-row">
            <div class="form-group"><label class="form-label">Wedding Name</label><input class="form-input" id="wf-name" value="${esc(wedding.wedding_name)}" /></div>
            <div class="form-group"><label class="form-label">Couple's Names</label><input class="form-input" id="wf-couple" value="${esc(wedding.couple_names)}" /></div>
          </div>
          <div class="form-row-3">
            <div class="form-group"><label class="form-label">Marriage Date</label><input class="form-input" id="wf-mdate" type="date" value="${esc(wedding.wedding_date)}" /></div>
            <div class="form-group"><label class="form-label">Marriage Time</label><input class="form-input" id="wf-mtime" value="${esc(wedding.marriage_time)}" /></div>
            <div class="form-group"><label class="form-label">Reception Time</label><input class="form-input" id="wf-rtime" value="${esc(wedding.reception_time)}" /></div>
          </div>
          <div class="form-row">
            <div class="form-group"><label class="form-label">Marriage Venue</label><input class="form-input" id="wf-mvenue" value="${esc(wedding.marriage_venue)}" /></div>
            <div class="form-group"><label class="form-label">Reception Venue</label><input class="form-input" id="wf-rvenue" value="${esc(wedding.reception_venue)}" /></div>
          </div>
          <div class="form-group"><label class="form-label">Gift Preferences Note</label><input class="form-input" id="wf-gifts" value="${esc(wedding.gift_notes)}" /></div>
          <button class="btn btn-primary" type="submit">Save Wedding & Venue Details</button>
        </form>
      </div>
      `
    );
    bindNavbar(navigate);

    document.getElementById("wed-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        const res = await api.updateWedding({
          wedding_name: document.getElementById("wf-name").value.trim(),
          couple_names: document.getElementById("wf-couple").value.trim(),
          wedding_date: document.getElementById("wf-mdate").value,
          marriage_time: document.getElementById("wf-mtime").value.trim(),
          reception_time: document.getElementById("wf-rtime").value.trim(),
          marriage_venue: document.getElementById("wf-mvenue").value.trim(),
          reception_venue: document.getElementById("wf-rvenue").value.trim(),
          gift_notes: document.getElementById("wf-gifts").value.trim(),
        });
        state.wedding = res.wedding;
        showToast("Wedding & venue details saved!");
      } catch (ex) { showToast(ex.message, "error"); }
    });

    const wid = state.wedding?.id;
    if (wid) {
      const refreshKpis = async () => {
        const grid = document.getElementById("marriage-kpi-grid");
        if (!grid) return;
        try {
          const fresh = await api.overview("marriage");
          const ms = fresh.marriage_stats;
          state.wedding = fresh.wedding;
          grid.innerHTML = `
            <div class="kpi-card"><div class="kpi-label">Marriage Capacity</div><div class="kpi-value">${ms.active_capacity}</div><div class="kpi-sub">${ms.occupied_seats} seated</div></div>
            <div class="kpi-card"><div class="kpi-label">Ceremony Arrived</div><div class="kpi-value" style="color:var(--seat-green);">${ms.arrived_guests}</div><div class="kpi-sub">${ms.not_arrived_guests} pending</div></div>
            <div class="kpi-card"><div class="kpi-label">Wheelchair Reserved</div><div class="kpi-value" style="color:var(--seat-blue);">${ms.wheelchair_required}</div><div class="kpi-sub">Of ${ms.wheelchair_capacity} spaces</div></div>
          `;
        } catch { /* ignore transient refresh error */ }
      };
      subscribeQuery((db, fs) => fs.doc(db, "weddings", wid), refreshKpis);
      subscribeQuery((db, fs) => fs.collection(db, "weddings", wid, "tables"), refreshKpis);
      subscribeQuery((db, fs) => fs.collection(db, "weddings", wid, "guests"), refreshKpis);
    }
  } catch (ex) {
    root.innerHTML = wrapOrganiserLayout("m-overview", `<div class="alert alert-error">${esc(ex.message)}</div>`);
    bindNavbar(navigate);
  }
}

// ---------- 9. Event Announcements ----------
export async function renderAnnouncementsPage(root, navigate) {
  root.innerHTML = wrapOrganiserLayout("m-announcements", `<div class="loading-box"><span class="spinner"></span> Loading announcements...</div>`);
  bindNavbar(navigate);

  const load = async () => {
    const data = await api.getAnnouncements();
    root.innerHTML = wrapOrganiserLayout(
      "m-announcements",
      `
      <div class="page-head">
        <div>
          <span class="eyebrow">${icons.bell} Guest Updates</span>
          <h1 class="mt-2">Event Announcements</h1>
          <p>Share arrival gates, ceremony timings, or shuttle updates directly on guest portals.</p>
        </div>
      </div>
      <div class="grid-2">
        <div class="card card-gold">
          <h3 style="font-size:1.15rem;" class="mb-2">Post New Announcement</h3>
          <form id="ann-form">
            <div class="form-group"><label class="form-label">Event</label><select class="form-select" id="ann-ev"><option value="marriage">Marriage</option><option value="reception">Reception</option><option value="both">Both Events</option></select></div>
            <div class="form-group"><label class="form-label">Title</label><input class="form-input" id="ann-title" required placeholder="e.g. Wheelchair Gate Access" /></div>
            <div class="form-group"><label class="form-label">Message</label><textarea class="form-textarea" id="ann-body" required placeholder="Share helpful details..."></textarea></div>
            <button class="btn btn-primary" type="submit">Publish Announcement</button>
          </form>
        </div>
        <div class="card">
          <h3 style="font-size:1.15rem;" class="mb-2">Published Updates</h3>
          ${data.announcements.map((a) => `
            <div class="flex items-center justify-between gap-2" style="padding:0.65rem 0;border-bottom:1px solid #EFE8DC;">
              <div>
                <span class="badge badge-gold">${esc(a.event_type)}</span>
                <div class="font-semibold text-sm mt-1">${esc(a.title)}</div>
                <div class="text-xs text-muted">${esc(a.body)}</div>
              </div>
              <button class="btn btn-danger btn-sm del-ann" data-id="${a.id}">Delete</button>
            </div>
          `).join("") || `<p class="text-sm text-muted">No announcements posted yet.</p>`}
        </div>
      </div>
      `
    );
    bindNavbar(navigate);

    document.getElementById("ann-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        await api.createAnnouncement({
          event_type: document.getElementById("ann-ev").value,
          title: document.getElementById("ann-title").value.trim(),
          body: document.getElementById("ann-body").value.trim(),
        });
        showToast("Announcement published!");
        await load();
      } catch (ex) { showToast(ex.message, "error"); }
    });
    root.querySelectorAll(".del-ann").forEach((b) => b.addEventListener("click", async () => {
      try {
        await api.deleteAnnouncement(b.dataset.id);
        showToast("Announcement deleted.");
        await load();
      } catch (ex) { showToast(ex.message, "error"); }
    }));
  };

  try {
    await load();
    const wid = state.wedding?.id;
    if (wid) {
      subscribeQuery((db, fs) => fs.collection(db, "weddings", wid, "announcements"), () => load().catch(() => {}));
    }
  } catch (ex) {
    root.innerHTML = wrapOrganiserLayout("m-announcements", `<div class="alert alert-error">${esc(ex.message)}</div>`);
    bindNavbar(navigate);
  }
}
