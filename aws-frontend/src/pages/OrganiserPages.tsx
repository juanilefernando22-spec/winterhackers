import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AppShell, DonutChart, fmtDate, StatusBadge } from "../components/Layout";
import { useAuth } from "../context/AuthContext";
import { api } from "../services/api";
import type {
  AllocationReport,
  AnnouncementItem,
  AuditItem,
  BedrockAdvice,
  DamageAlert,
  EmergencyRequest,
  EventType,
  FloorTable,
  GuestRecord,
  SeatingStats,
  TableCondition,
  UnassignedGuest,
  Wedding,
} from "../types";

export const ReceptionOverviewPage: React.FC = () => {
  const { wedding, showToast } = useAuth();
  const [stats, setStats] = useState<SeatingStats | null>(null);
  const [audit, setAudit] = useState<AuditItem[]>([]);
  const [err, setErr] = useState("");

  const load = useCallback(async () => {
    if (!wedding?.id) return;
    try {
      const res = await api.getWedding(wedding.id, "reception");
      setStats(res.stats || null);
      setAudit(res.audit || []);
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Failed to load overview.");
    }
  }, [wedding?.id]);

  useEffect(() => {
    load();
    const timer = window.setInterval(load, 20000);
    return () => window.clearInterval(timer);
  }, [load]);

  return (
    <AppShell>
      {err && <div className="alert alert-error">{err}</div>}
      {!wedding || !stats ? (
        <div className="loading-box"><span className="spinner" /> Loading dashboard...</div>
      ) : (
        <>
          <div className="page-head">
            <div>
              <span className="eyebrow">Section 1 &middot; Reception Control Centre</span>
              <h1 className="mt-2">{wedding.couple_names} — {wedding.wedding_name}</h1>
              <p>{fmtDate(wedding.reception_date)} at {wedding.reception_time} &middot; {wedding.reception_venue}</p>
            </div>
            <div className="flex gap-2 flex-wrap">
              <span className="wedding-code-pill">{wedding.wedding_code}</span>
              <button
                className="btn btn-outline btn-sm"
                onClick={() => navigator.clipboard?.writeText(wedding.wedding_code).then(() => showToast(`Copied: ${wedding.wedding_code}`))}
              >
                Copy Code
              </button>
              <Link className="btn btn-primary btn-sm" to="/reception/allocate">Run AI Seating</Link>
            </div>
          </div>

          {stats.open_damage_alerts > 0 && (
            <div className="alert alert-damage flex items-center justify-between flex-wrap gap-2">
              <div><strong>URGENT TABLE DAMAGE ALERT:</strong> {stats.open_damage_alerts} table(s) need validated reassignment approval.</div>
              <Link className="btn btn-danger btn-sm" to="/reception/damage">Review &amp; Approve Plan</Link>
            </div>
          )}
          {(stats.overflow_seats > 0 || stats.pending_emergencies > 0) && (
            <div className="alert alert-warn flex items-center justify-between flex-wrap gap-2">
              <div><strong>OVERFLOW ALERT:</strong> {stats.overflow_seats} extra seat(s) needed beyond active capacity.</div>
              <Link className="btn btn-outline btn-sm" to="/reception/emergency">Manage Emergency Tables</Link>
            </div>
          )}

          <div className="grid-4 mb-3">
            <div className="kpi-card"><div className="kpi-label">Registered Guests</div><div className="kpi-value">{stats.total_registered_guests}</div><div className="kpi-sub">{stats.priority_guests} priority parties</div></div>
            <div className="kpi-card"><div className="kpi-label">Expected Attendees</div><div className="kpi-value">{stats.total_expected_attendees}</div><div className="kpi-sub">Active cap: {stats.active_capacity}</div></div>
            <div className="kpi-card"><div className="kpi-label">Guests Arrived</div><div className="kpi-value" style={{ color: "var(--seat-green)" }}>{stats.arrived_guests}</div><div className="kpi-sub">{stats.arrived_heads} attendee(s)</div></div>
            <div className="kpi-card"><div className="kpi-label">Not Arrived</div><div className="kpi-value" style={{ color: "var(--gold-dark)" }}>{stats.not_arrived_guests}</div><div className="kpi-sub">Pending QR check-in</div></div>
            <div className="kpi-card"><div className="kpi-label">Available Seats</div><div className="kpi-value" style={{ color: "var(--seat-green)" }}>{stats.available_seats}</div><div className="kpi-sub">Excl. damaged tables</div></div>
            <div className="kpi-card"><div className="kpi-label">Occupied Seats</div><div className="kpi-value">{stats.occupied_seats}</div><div className="kpi-sub">Confirmed physical seats</div></div>
            <div className="kpi-card"><div className="kpi-label">Wheelchair Needed</div><div className="kpi-value" style={{ color: "var(--seat-blue)" }}>{stats.wheelchair_required}</div><div className="kpi-sub">Of {stats.wheelchair_capacity} reserved</div></div>
            <div className="kpi-card"><div className="kpi-label">Emergency Seats</div><div className="kpi-value">{stats.emergency_seats_available}</div><div className="kpi-sub">{stats.additional_guests} walk-in(s)</div></div>
          </div>

          <div className="grid-2 mb-3">
            <div className="card">
              <h3 style={{ fontSize: "1.15rem" }} className="mb-2">Attendance Overview</h3>
              <div className="flex items-center gap-3 flex-wrap">
                <DonutChart
                  segments={[{ color: "#2F855A", value: stats.arrived_guests }, { color: "#DFC387", value: stats.not_arrived_guests }]}
                  centerValue={`${stats.total_registered_guests ? Math.round((stats.arrived_guests / stats.total_registered_guests) * 100) : 0}%`}
                  centerLabel="Arrived"
                />
                <div className="text-sm" style={{ display: "grid", gap: "0.4rem" }}>
                  <div>Arrived: <strong>{stats.arrived_guests}</strong></div>
                  <div>Not Arrived: <strong>{stats.not_arrived_guests}</strong></div>
                  <div>Walk-ins: <strong>{stats.additional_guests}</strong></div>
                </div>
              </div>
            </div>
            <div className="card">
              <h3 style={{ fontSize: "1.15rem" }} className="mb-2">Capacity Balance</h3>
              <div className="flex items-center gap-3 flex-wrap">
                <DonutChart
                  segments={[{ color: "#718096", value: stats.occupied_seats }, { color: "#2F855A", value: stats.available_seats }, { color: "#2B6CB0", value: stats.wheelchair_required }]}
                  centerValue={`${stats.active_capacity ? Math.round((stats.occupied_seats / stats.active_capacity) * 100) : 0}%`}
                  centerLabel="Seated"
                />
                <div className="text-sm" style={{ display: "grid", gap: "0.4rem" }}>
                  <div>Occupied: <strong>{stats.occupied_seats}</strong></div>
                  <div>Available: <strong>{stats.available_seats}</strong></div>
                  <div>Wheelchair Req.: <strong>{stats.wheelchair_required}</strong></div>
                </div>
              </div>
            </div>
          </div>

          <div className="card">
            <div className="flex items-center justify-between mb-2 flex-wrap gap-2">
              <h3 style={{ fontSize: "1.15rem" }}>Seating Change Audit Log</h3>
              <button className="btn btn-outline btn-sm" onClick={() => api.exportGuestsCsv(wedding.id).catch((e) => showToast(e.message, "error"))}>
                Export Guests CSV
              </button>
            </div>
            {audit.length ? (
              audit.map((a, idx) => (
                <div key={idx} className="flex items-center justify-between gap-2" style={{ padding: "0.55rem 0", borderBottom: "1px solid #EFE8DC" }}>
                  <div>
                    <strong className="text-sm">{a.action.replaceAll("_", " ")}</strong> <span className="badge badge-gold">{a.event_type}</span>
                    <div className="text-xs text-muted">{a.details}</div>
                  </div>
                  <span className="text-xs text-muted">{fmtDate(a.created_at)}</span>
                </div>
              ))
            ) : (
              <p className="text-sm text-muted">No changes recorded yet.</p>
            )}
          </div>
        </>
      )}
    </AppShell>
  );
};

export const GuestManagementPage: React.FC = () => {
  const { wedding, showToast } = useAuth();
  const [guests, setGuests] = useState<GuestRecord[]>([]);
  const [search, setSearch] = useState("");
  const [wc, setWc] = useState("All");
  const [prio, setPrio] = useState("All");
  const [sort, setSort] = useState("created_at");
  const [editing, setEditing] = useState<GuestRecord | null>(null);

  const load = useCallback(async () => {
    if (!wedding?.id) return;
    const res = await api.listGuests(wedding.id, { event_type: "reception", search, wheelchair: wc, priority: prio, sort });
    setGuests(res.guests);
  }, [wedding?.id, search, wc, prio, sort]);

  useEffect(() => {
    load().catch((e) => showToast(e.message, "error"));
  }, [load, showToast]);

  const saveEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editing) return;
    try {
      await api.updateGuest(editing.id, {
        full_name: editing.full_name,
        phone: editing.phone,
        attending_count: editing.attending_count,
        group_name: editing.group_name,
        priority_seating: editing.priority_seating,
        has_wheelchair: editing.wheelchair_count > 0,
        wheelchair_count: editing.wheelchair_count,
        cancelled: editing.cancelled,
      });
      setEditing(null);
      showToast("Guest updated.");
      await load();
    } catch (ex) {
      showToast(ex instanceof Error ? ex.message : "Update failed.", "error");
    }
  };

  return (
    <AppShell>
      <div className="page-head">
        <div>
          <span className="eyebrow">Guest Management</span>
          <h1 className="mt-2">Registered Guests &amp; Priority Seating</h1>
          <p>Search, edit attendance, toggle front-row priority, or cancel bookings to release seats.</p>
        </div>
        <div className="flex gap-2 flex-wrap">
          {wedding && <button className="btn btn-outline btn-sm" onClick={() => api.exportGuestsCsv(wedding.id)}>Export CSV</button>}
          <Link className="btn btn-primary btn-sm" to="/reception/allocate">Re-Run AI Seating</Link>
        </div>
      </div>

      <div className="card">
        <div className="filter-bar">
          <input className="form-input" placeholder="Search name, ID, phone, group..." value={search} onChange={(e) => setSearch(e.target.value)} />
          <select className="form-select" value={wc} onChange={(e) => setWc(e.target.value)}>
            <option value="All">Wheelchair: All</option><option value="Yes">Wheelchair: Yes</option><option value="No">Wheelchair: No</option>
          </select>
          <select className="form-select" value={prio} onChange={(e) => setPrio(e.target.value)}>
            <option value="All">Priority: All</option><option value="Yes">Priority: Yes</option><option value="No">Priority: No</option>
          </select>
          <select className="form-select" value={sort} onChange={(e) => setSort(e.target.value)}>
            <option value="created_at">Sort: Newest</option><option value="name">Sort: Name</option><option value="attending">Sort: Party Size</option><option value="priority">Sort: Priority</option>
          </select>
        </div>

        <div className="table-wrap">
          <table>
            <thead><tr><th>Guest</th><th>IDs</th><th>Phone</th><th>Attendance</th><th>Wheelchair</th><th>Priority</th><th>Reception Table</th><th>Action</th></tr></thead>
            <tbody>
              {guests.length ? (
                guests.map((g) => (
                  <tr key={g.id}>
                    <td><div className="font-semibold">{g.full_name} {g.is_walk_in && <span className="badge badge-blush">Walk-in</span>}</div><div className="text-xs text-muted">{g.group_name || "Individual"} &middot; {g.food_preference}</div></td>
                    <td><div className="text-xs font-semibold">{g.invitation_id}</div><div className="text-xs text-muted">{g.registration_id}</div></td>
                    <td>{g.phone}</td>
                    <td>{g.attending_count} <StatusBadge status={g.attendance_status || g.reception_status} /></td>
                    <td>{g.has_wheelchair ? <span className="badge badge-blue">Yes ({g.wheelchair_count})</span> : <span className="text-xs text-muted">No</span>}</td>
                    <td>
                      <select
                        className="form-select"
                        style={{ width: "auto", padding: "0.3rem 0.5rem", fontSize: "0.82rem" }}
                        value={g.priority_seating ? "1" : "0"}
                        onChange={async (e) => {
                          await api.updateGuest(g.id, { priority_seating: e.target.value === "1" });
                          showToast("Priority updated.");
                          await load();
                        }}
                      >
                        <option value="0">No</option><option value="1">Yes (Front Row)</option>
                      </select>
                    </td>
                    <td className="text-xs font-semibold">{g.reception_assignment?.summary || "Unassigned"}</td>
                    <td><button className="btn btn-outline btn-sm" onClick={() => setEditing({ ...g })}>Edit</button></td>
                  </tr>
                ))
              ) : (
                <tr><td colSpan={8} className="text-center text-muted" style={{ padding: "2rem" }}>No guests match these filters.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {editing && (
        <div className="modal-backdrop" onClick={() => setEditing(null)}>
          <div className="modal-panel" onClick={(e) => e.stopPropagation()}>
            <h3 style={{ fontSize: "1.3rem" }} className="mb-2">Edit Guest: {editing.full_name}</h3>
            <form onSubmit={saveEdit}>
              <div className="form-row">
                <div className="form-group"><label className="form-label">Full Name</label><input className="form-input" value={editing.full_name} onChange={(e) => setEditing({ ...editing, full_name: e.target.value })} /></div>
                <div className="form-group"><label className="form-label">Phone</label><input className="form-input" value={editing.phone} onChange={(e) => setEditing({ ...editing, phone: e.target.value })} /></div>
              </div>
              <div className="form-row">
                <div className="form-group"><label className="form-label">Attending</label><input className="form-input" type="number" min={1} max={20} value={editing.attending_count} onChange={(e) => setEditing({ ...editing, attending_count: Number(e.target.value) })} /></div>
                <div className="form-group"><label className="form-label">Group</label><input className="form-input" value={editing.group_name} onChange={(e) => setEditing({ ...editing, group_name: e.target.value })} /></div>
              </div>
              <div className="form-row">
                <div className="form-group"><label className="form-label">Priority Seating?</label><select className="form-select" value={editing.priority_seating ? "1" : "0"} onChange={(e) => setEditing({ ...editing, priority_seating: e.target.value === "1" })}><option value="0">No</option><option value="1">Yes</option></select></div>
                <div className="form-group"><label className="form-label">Wheelchair Count</label><input className="form-input" type="number" min={0} value={editing.wheelchair_count} onChange={(e) => setEditing({ ...editing, wheelchair_count: Number(e.target.value) })} /></div>
              </div>
              <label className="flex items-center gap-1 mb-2" style={{ color: "var(--seat-red)", fontWeight: 600 }}>
                <input type="checkbox" checked={editing.cancelled} onChange={(e) => setEditing({ ...editing, cancelled: e.target.checked })} /> Mark as Cancelled (releases assigned seats)
              </label>
              <div className="flex justify-between gap-2 mt-3">
                <button type="button" className="btn btn-outline" onClick={() => setEditing(null)}>Close</button>
                <button type="submit" className="btn btn-primary">Save Changes</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </AppShell>
  );
};

export const AIAllocationPage: React.FC = () => {
  const { wedding, showToast } = useAuth();
  const [report, setReport] = useState<AllocationReport | null>(null);
  const [advice, setAdvice] = useState<BedrockAdvice | null>(null);
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState(false);

  const run = async (ev: EventType, preserve: boolean) => {
    if (!wedding?.id) return;
    setBusy(true);
    try {
      const res = preserve ? await api.allocateSeating(wedding.id, ev, true) : await api.recalculateSeating(wedding.id, ev);
      setReport(res);
      showToast(`Allocation completed for ${ev}!`);
    } catch (ex) {
      showToast(ex instanceof Error ? ex.message : "Allocation failed.", "error");
    } finally {
      setBusy(false);
    }
  };

  const askBedrock = async (ev: EventType) => {
    if (!wedding?.id) return;
    try {
      const res = await api.getBedrockAdvice(wedding.id, "seating", ev, question);
      setAdvice(res);
    } catch (ex) {
      showToast(ex instanceof Error ? ex.message : "Amazon Bedrock is not configured.", "error");
    }
  };

  return (
    <AppShell>
      <div className="page-head">
        <div>
          <span className="eyebrow">Constraint Optimisation Engine + Amazon Bedrock</span>
          <h1 className="mt-2">AI-Assisted Smart Seating Allocation</h1>
          <p>Physical seating constraints are strictly enforced by the deterministic backend solver (DB transactions + UNIQUE seat constraints). Amazon Bedrock provides optional recommendations &amp; explanations.</p>
        </div>
      </div>

      <div className="grid-2 mb-3">
        <div className="card card-gold">
          <h3 style={{ fontSize: "1.2rem" }}>Reception Seating Allocation</h3>
          <div className="flex gap-2 flex-wrap mt-3">
            <button className="btn btn-primary" disabled={busy} onClick={() => run("reception", true)}>Allocate New (Keep Existing)</button>
            <button className="btn btn-outline" disabled={busy} onClick={() => run("reception", false)}>Full Fresh Re-Optimise</button>
          </div>
        </div>
        <div className="card card-blush">
          <h3 style={{ fontSize: "1.2rem" }}>Marriage Ceremony Allocation</h3>
          <div className="flex gap-2 flex-wrap mt-3">
            <button className="btn btn-primary" disabled={busy} onClick={() => run("marriage", true)}>Allocate New (Keep Existing)</button>
            <button className="btn btn-outline" disabled={busy} onClick={() => run("marriage", false)}>Full Fresh Re-Optimise</button>
          </div>
        </div>
      </div>

      <div className="card mb-3">
        <h3 style={{ fontSize: "1.15rem" }}>Amazon Bedrock Seating Advisor (Optional)</h3>
        <p className="text-xs text-muted mt-1">Only anonymized counts &amp; table metadata are sent to Bedrock — zero guest PII.</p>
        <div className="input-inline mt-2">
          <input className="form-input" value={question} onChange={(e) => setQuestion(e.target.value)} placeholder="Ask e.g. How should I balance large families near the stage?" />
          <button className="btn btn-dark" onClick={() => askBedrock("reception")}>Get AI Advice</button>
        </div>
        {advice && (
          <div className="mt-2">
            <div className="flex items-center justify-between">
              <strong>{advice.headline}</strong>
              <span className="badge badge-gold">{advice.model_id}</span>
            </div>
            <p className="text-sm text-muted mt-1">{advice.explanation}</p>
            <ul className="text-sm mt-1" style={{ marginLeft: "1.2rem" }}>
              {advice.recommendations.map((r, i) => <li key={i}>{r}</li>)}
            </ul>
            <p className="text-xs text-muted mt-1">{advice.constraint_guarantee}</p>
          </div>
        )}
      </div>

      {report && (
        <div className="card">
          <h3 style={{ fontSize: "1.2rem" }}>Allocation Report — {report.event_type.toUpperCase()}</h3>
          <div className="grid-3 mt-2">
            <div className="kpi-card"><div className="kpi-label">Guests Placed</div><div className="kpi-value">{report.assigned_guests}</div></div>
            <div className="kpi-card"><div className="kpi-label">Seats Assigned</div><div className="kpi-value">{report.assigned_seats}</div></div>
            <div className="kpi-card"><div className="kpi-label">Overflow Seats</div><div className="kpi-value" style={{ color: report.overflow_seats ? "var(--seat-red)" : "var(--seat-green)" }}>{report.overflow_seats}</div></div>
          </div>
          {report.conflicts.length > 0 ? (
            <div className="alert alert-warn mt-2">
              <ul style={{ margin: "0 0 0 1.2rem" }}>
                {report.conflicts.map((c) => <li key={c.guest_id}><strong>{c.guest_name}</strong>: {c.reason}</li>)}
              </ul>
            </div>
          ) : (
            <div className="alert alert-success mt-2">Zero conflicts! Every active attendee fits within table capacity and accessibility constraints.</div>
          )}
          <div className="flex gap-2 mt-3 flex-wrap">
            <Link className="btn btn-primary btn-sm" to={`/${report.event_type}/map`}>Open Interactive Seating Map</Link>
            {report.overflow_seats > 0 && <Link className="btn btn-danger btn-sm" to="/reception/emergency">Approve Emergency Tables</Link>}
          </div>
        </div>
      )}
    </AppShell>
  );
};

export const SeatingMapPage: React.FC<{ eventType: EventType }> = ({ eventType }) => {
  const { wedding, showToast } = useAuth();
  const [tables, setTables] = useState<FloorTable[]>([]);
  const [unassigned, setUnassigned] = useState<UnassignedGuest[]>([]);
  const [selected, setSelected] = useState<FloorTable | null>(null);
  const [dragGuest, setDragGuest] = useState<number | null>(null);

  const load = useCallback(async () => {
    if (!wedding?.id) return;
    const res = await api.getSeating(wedding.id, eventType);
    setTables(res.tables);
    setUnassigned(res.unassigned_guests);
  }, [wedding?.id, eventType]);

  useEffect(() => {
    load().catch((e) => showToast(e.message, "error"));
  }, [load, showToast]);

  const move = async (guestId: number, tableId: number) => {
    if (!wedding?.id) return;
    try {
      const res = await api.moveGuest(wedding.id, eventType, guestId, tableId);
      showToast(`Moved to ${res.table_code} (Seats ${res.seats.join(", ")})`);
      setSelected(null);
      await load();
    } catch (ex) {
      showToast(ex instanceof Error ? ex.message : "Move rejected.", "error");
    }
  };

  return (
    <AppShell>
      <div className="page-head">
        <div>
          <span className="eyebrow">{eventType === "marriage" ? "Section 2 · Marriage" : "Section 1 · Reception"}</span>
          <h1 className="mt-2">Interactive {eventType === "marriage" ? "Marriage" : "Reception"} Seating Chart</h1>
          <p>Click any table to inspect or move guests with live capacity &amp; wheelchair validation.</p>
        </div>
        <Link className="btn btn-primary btn-sm" to="/reception/allocate">AI Re-Optimise</Link>
      </div>

      <div className="legend">
        <span className="legend-item"><span className="legend-dot" style={{ background: "var(--seat-green)" }} /> Available</span>
        <span className="legend-item"><span className="legend-dot" style={{ background: "var(--seat-gold)" }} /> Priority</span>
        <span className="legend-item"><span className="legend-dot" style={{ background: "var(--seat-blue)" }} /> Wheelchair</span>
        <span className="legend-item"><span className="legend-dot" style={{ background: "var(--seat-red)" }} /> Damaged</span>
        <span className="legend-item"><span className="legend-dot" style={{ background: "var(--seat-grey)" }} /> Occupied</span>
      </div>

      {unassigned.length > 0 && (
        <div className="card card-blush mb-3">
          <div className="font-semibold text-sm mb-2">Unassigned Guests (Drag onto a table)</div>
          <div className="flex flex-wrap gap-2">
            {unassigned.map((u) => (
              <div key={u.id} className="draggable-guest" draggable onDragStart={() => setDragGuest(u.id)}>
                <span><strong>{u.full_name}</strong> ({u.attending_count})</span>
                {u.has_wheelchair && <span className="badge badge-blue">WC</span>}
                {u.priority_seating && <span className="badge badge-gold">P</span>}
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="floor-plan-stage">
        <div className="stage-banner">{eventType === "marriage" ? "Sacred Mandapam & Main Stage" : "Couple's Grand Stage & Welcome Entrance"}</div>
        <div className="tables-grid">
          {tables.map((t) => {
            const cls =
              t.condition_status !== "Available" && t.condition_status !== "Occupied"
                ? "t-damaged"
                : t.is_emergency
                ? "t-emergency"
                : t.is_priority_zone
                ? "t-priority"
                : t.wheelchair_capacity > 0
                ? "t-wheelchair"
                : "t-available";
            return (
              <div
                key={t.id}
                className={`floor-table-card ${cls}`}
                onClick={() => setSelected(t)}
                onDragOver={(e) => e.preventDefault()}
                onDrop={() => {
                  if (dragGuest) {
                    move(dragGuest, t.id);
                    setDragGuest(null);
                  }
                }}
              >
                <div className="flex items-center justify-between gap-1">
                  <strong style={{ fontFamily: "var(--font-serif)", fontSize: "1.06rem" }}>{t.table_code}</strong>
                  {t.is_emergency ? (
                    <span className="badge badge-gold">{t.emergency_approved ? "Emg. Active" : "Emg. Locked"}</span>
                  ) : (
                    <StatusBadge status={t.condition_status} />
                  )}
                </div>
                <div className="text-xs text-muted">{t.label}</div>
                <div className="seat-ring">
                  {t.seats.map((s) => (
                    <div key={s.seat_id} className={`seat-chip seat-${s.status}`} title={`Seat ${s.seat_number}: ${s.guest_name || s.status}`}>
                      {s.is_wheelchair_seat || s.status === "WheelchairReserved" ? "♿" : s.seat_number}
                    </div>
                  ))}
                </div>
                <div className="flex items-center justify-between text-xs text-muted">
                  <span>{t.occupied_count}/{t.capacity} seats</span>
                  <span>{t.wheelchair_capacity ? `♿ ${t.wheelchair_capacity} WC` : t.row_group}</span>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {selected && (
        <div className="modal-backdrop" onClick={() => setSelected(null)}>
          <div className="modal-panel" onClick={(e) => e.stopPropagation()}>
            <h3 style={{ fontSize: "1.3rem" }} className="mb-2">{selected.table_code} — {selected.label}</h3>
            <div className="flex gap-2 flex-wrap mb-2">
              <StatusBadge status={selected.condition_status} />
              <span className="badge badge-grey">{selected.occupied_count}/{selected.capacity} Seats</span>
              <span className="badge badge-blue">{selected.wheelchair_capacity} WC</span>
            </div>
            {Array.from(new Map(selected.seats.filter((s) => s.guest_id).map((s) => [s.guest_id!, s])).values()).map((g) => (
              <div key={g.guest_id} className="flex items-center justify-between gap-2" style={{ padding: "0.55rem 0", borderBottom: "1px solid #EFE8DC" }}>
                <div>
                  <strong>{g.guest_name}</strong> {g.arrived && <span className="badge badge-green">Arrived</span>}
                  <div className="text-xs text-muted">{g.registration_id}</div>
                </div>
                <select className="form-select" style={{ width: "auto", padding: "0.3rem 0.5rem", fontSize: "0.78rem" }} defaultValue="" onChange={(e) => e.target.value && move(g.guest_id!, Number(e.target.value))}>
                  <option value="">Move to...</option>
                  {tables.filter((o) => o.id !== selected.id && ["Available", "Occupied"].includes(o.condition_status) && (!o.is_emergency || o.emergency_approved)).map((o) => (
                    <option key={o.id} value={o.id}>{o.table_code} ({o.free_count} free)</option>
                  ))}
                </select>
              </div>
            ))}
            <div className="mt-3"><button className="btn btn-outline" onClick={() => setSelected(null)}>Close</button></div>
          </div>
        </div>
      )}
    </AppShell>
  );
};

export const CheckInPage: React.FC = () => {
  const { wedding, showToast } = useAuth();
  const [evType, setEvType] = useState<EventType>("reception");
  const [qrPayload, setQrPayload] = useState("");
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<GuestRecord[]>([]);
  const [banner, setBanner] = useState<{ ok: boolean; msg: string } | null>(null);

  const scan = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await api.checkinScan(evType, qrPayload.trim());
      setBanner({ ok: true, msg: `✓ CHECKED IN — ${res.guest.full_name} · Table: ${res.assignment.summary}` });
      showToast(`${res.guest.full_name} marked Arrived!`);
      setQrPayload("");
    } catch (ex) {
      setBanner({ ok: false, msg: ex instanceof Error ? ex.message : "Check-in failed." });
      showToast(ex instanceof Error ? ex.message : "Check-in failed.", "error");
    }
  };

  const search = async () => {
    if (!wedding?.id || query.trim().length < 2) return;
    const res = await api.checkinSearch(wedding.id, query.trim(), evType);
    setResults(res.results);
  };

  return (
    <AppShell>
      <div className="page-head">
        <div>
          <span className="eyebrow">Entrance Desk</span>
          <h1 className="mt-2">QR Code Check-In &amp; Manual Search</h1>
          <p>Duplicate check-ins are blocked transactionally on the backend.</p>
        </div>
        <select className="form-select" style={{ width: "auto" }} value={evType} onChange={(e) => setEvType(e.target.value as EventType)}>
          <option value="reception">Check-In For: Reception</option>
          <option value="marriage">Check-In For: Marriage</option>
        </select>
      </div>
      <div className="grid-2">
        <div className="card card-gold">
          <h3 style={{ fontSize: "1.18rem" }} className="mb-2">Scan / Enter QR Payload</h3>
          <form onSubmit={scan}>
            <div className="input-inline">
              <input className="form-input" value={qrPayload} onChange={(e) => setQrPayload(e.target.value)} placeholder="WW|WWG-2026-...|... or WWG-..." />
              <button className="btn btn-primary" type="submit">Verify &amp; Check In</button>
            </div>
          </form>
          {banner && <div className={`alert ${banner.ok ? "alert-success" : "alert-error"} mt-2`}>{banner.msg}</div>}
        </div>
        <div className="card">
          <h3 style={{ fontSize: "1.18rem" }} className="mb-2">Manual Guest Lookup</h3>
          <div className="input-inline">
            <input className="form-input" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search name, INV-101, or mobile..." />
            <button className="btn btn-dark" onClick={search}>Search</button>
          </div>
          <div className="mt-3">
            {results.map((g) => (
              <div key={g.id} className="flex items-center justify-between gap-2" style={{ padding: "0.6rem 0", borderBottom: "1px solid #EFE8DC" }}>
                <div>
                  <strong>{g.full_name}</strong> ({g.invitation_id})
                  <div className="text-xs text-muted">{g.phone} &middot; {g.assignment?.summary}</div>
                </div>
                <button
                  className="btn btn-primary btn-sm"
                  onClick={async () => {
                    try {
                      const res = await api.checkinManual(evType, g.id);
                      setBanner({ ok: true, msg: `✓ CHECKED IN — ${res.guest.full_name} · Table: ${res.assignment.summary}` });
                      showToast(`${res.guest.full_name} checked in!`);
                    } catch (ex) {
                      setBanner({ ok: false, msg: ex instanceof Error ? ex.message : "Already checked in." });
                    }
                  }}
                >
                  Check In
                </button>
              </div>
            ))}
          </div>
        </div>
      </div>
    </AppShell>
  );
};

export const EmergencyPage: React.FC = () => {
  const { wedding, showToast } = useAuth();
  const [stats, setStats] = useState<SeatingStats | null>(null);
  const [emTables, setEmTables] = useState<Array<{ id: number; table_code: string; capacity: number; emergency_approved: boolean; condition_note: string }>>([]);
  const [requests, setRequests] = useState<EmergencyRequest[]>([]);
  const [wiName, setWiName] = useState("");
  const [wiPhone, setWiPhone] = useState("");
  const [wiAtt, setWiAtt] = useState(4);
  const [wiWc, setWiWc] = useState(0);

  const load = useCallback(async () => {
    if (!wedding?.id) return;
    const res = await api.getEmergencies(wedding.id, "reception");
    setStats(res.stats);
    setEmTables(res.emergency_tables);
    setRequests(res.requests);
  }, [wedding?.id]);

  useEffect(() => {
    load().catch((e) => showToast(e.message, "error"));
  }, [load, showToast]);

  const addWalkIn = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!wedding?.id) return;
    try {
      const res = await api.addWalkIn(wedding.id, {
        event_type: "reception",
        full_name: wiName.trim(),
        phone: wiPhone.trim() || "9000000000",
        attending_count: Number(wiAtt),
        has_wheelchair: Number(wiWc) > 0,
        wheelchair_count: Number(wiWc),
      });
      showToast(res.allocation.overflow_seats > 0 ? `Overflow detected (${res.allocation.overflow_seats} seats needed).` : "Walk-in guest seated!");
      setWiName("");
      setWiPhone("");
      await load();
    } catch (ex) {
      showToast(ex instanceof Error ? ex.message : "Could not add walk-in.", "error");
    }
  };

  return (
    <AppShell>
      <div className="page-head">
        <div>
          <span className="eyebrow">Capacity Protection</span>
          <h1 className="mt-2">Overflow &amp; Emergency Seating</h1>
          <p>Approve or reject reserve emergency tables — never exceeding physical capacity.</p>
        </div>
      </div>
      {stats && (stats.overflow_seats > 0 ? (
        <div className="alert alert-damage"><strong>Overflow Detected:</strong> Need {stats.overflow_seats} extra seat(s).</div>
      ) : (
        <div className="alert alert-success">Normal capacity covers all {stats.total_expected_attendees} expected attendees ({stats.available_seats} vacant).</div>
      ))}
      <div className="grid-2 mb-3">
        <div className="card card-blush">
          <h3 style={{ fontSize: "1.15rem" }} className="mb-2">Register Walk-In Guest</h3>
          <form onSubmit={addWalkIn}>
            <div className="form-row">
              <div className="form-group"><label className="form-label">Guest Name</label><input className="form-input" required value={wiName} onChange={(e) => setWiName(e.target.value)} /></div>
              <div className="form-group"><label className="form-label">Phone</label><input className="form-input" value={wiPhone} onChange={(e) => setWiPhone(e.target.value)} /></div>
            </div>
            <div className="form-row">
              <div className="form-group"><label className="form-label">Attendees</label><input className="form-input" type="number" min={1} max={20} value={wiAtt} onChange={(e) => setWiAtt(Number(e.target.value))} /></div>
              <div className="form-group"><label className="form-label">Wheelchair Users</label><input className="form-input" type="number" min={0} max={10} value={wiWc} onChange={(e) => setWiWc(Number(e.target.value))} /></div>
            </div>
            <button className="btn btn-primary" type="submit">Add Walk-In &amp; Recalculate</button>
          </form>
        </div>
        <div className="card">
          <h3 style={{ fontSize: "1.15rem" }} className="mb-2">Reserve Emergency Tables</h3>
          {emTables.map((t) => (
            <div key={t.id} className="flex items-center justify-between gap-2" style={{ padding: "0.65rem 0", borderBottom: "1px solid #EFE8DC" }}>
              <div><strong>{t.table_code}</strong> — {t.capacity} seats <div className="text-xs text-muted">{t.condition_note}</div></div>
              {t.emergency_approved ? (
                <span className="badge badge-green">Approved</span>
              ) : (
                <div className="flex gap-1">
                  <button className="btn btn-success btn-sm" onClick={async () => { await api.emergencySeating(wedding!.id, { action: "approve", table_id: t.id, event_type: "reception" }); showToast("Emergency table approved!"); await load(); }}>Approve</button>
                  <button className="btn btn-danger btn-sm" onClick={async () => { await api.emergencySeating(wedding!.id, { action: "reject", table_id: t.id, event_type: "reception" }); showToast("Emergency table rejected."); await load(); }}>Reject</button>
                </div>
              )}
            </div>
          ))}
        </div>
      </div>
      {requests.length > 0 && (
        <div className="card">
          <h3 style={{ fontSize: "1.15rem" }} className="mb-2">Overflow Requests</h3>
          {requests.map((r) => (
            <div key={r.id} className="flex items-center justify-between gap-2" style={{ padding: "0.6rem 0", borderBottom: "1px solid #EFE8DC" }}>
              <div><strong>{r.table_code}</strong> ({r.capacity} seats) <StatusBadge status={r.status} /><div className="text-xs text-muted">{r.requested_reason}</div></div>
              {r.status === "Pending" && (
                <div className="flex gap-1">
                  <button className="btn btn-success btn-sm" onClick={async () => { await api.emergencySeating(wedding!.id, { action: "approve", request_id: r.id }); await load(); }}>Approve</button>
                  <button className="btn btn-danger btn-sm" onClick={async () => { await api.emergencySeating(wedding!.id, { action: "reject", request_id: r.id }); await load(); }}>Reject</button>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </AppShell>
  );
};

export const DamageAlertsPage: React.FC = () => {
  const { wedding, showToast } = useAuth();
  const [alerts, setAlerts] = useState<DamageAlert[]>([]);
  const [tables, setTables] = useState<Array<{ id: number; table_code: string; label: string; capacity: number; condition_status: TableCondition }>>([]);
  const [pendingCond, setPendingCond] = useState<Record<number, TableCondition>>({});

  const load = useCallback(async () => {
    if (!wedding?.id) return;
    const res = await api.getDamageAlerts(wedding.id, "reception");
    setAlerts(res.alerts);
    setTables(res.tables);
  }, [wedding?.id]);

  useEffect(() => {
    load().catch((e) => showToast(e.message, "error"));
  }, [load, showToast]);

  return (
    <AppShell>
      <div className="page-head">
        <div>
          <span className="eyebrow">Safety &amp; Facility Monitoring</span>
          <h1 className="mt-2">Physical Table Damage Alerts</h1>
          <p>Guests are never automatically moved until you approve the validated replacement seating plan.</p>
        </div>
      </div>
      {alerts.filter((a) => a.status === "Open").map((a) => (
        <div key={a.id} className="alert alert-damage" style={{ flexDirection: "column" }}>
          <div className="flex items-center justify-between flex-wrap gap-2" style={{ width: "100%" }}>
            <strong>RED ALERT: {a.table_code} ({a.condition_status}) — {a.affected_guests_count} Guest Group(s) Affected</strong>
            <button
              className="btn btn-danger btn-sm"
              onClick={async () => {
                try {
                  const res = await api.emergencySeating(wedding!.id, { action: "approve_damage_plan", report_id: a.id });
                  showToast(`Moved ${res.moved_seats} seat(s) safely!`);
                  await load();
                } catch (ex) {
                  showToast(ex instanceof Error ? ex.message : "Could not approve plan.", "error");
                }
              }}
            >
              Approve Validated Reassignment
            </button>
          </div>
          <div className="text-xs mt-1">
            {a.proposed_plan.map((p, i) => (
              <div key={i}>• <strong>{p.guest_name}</strong>: Seat {p.from_seat} → {p.to_table_code} {p.to_seat ? `(Seat ${p.to_seat})` : ""} {p.validated ? "✓" : "⚠ Needs Emergency Table"}</div>
            ))}
          </div>
        </div>
      ))}
      <div className="card">
        <div className="table-wrap">
          <table>
            <thead><tr><th>Table</th><th>Capacity</th><th>Status</th><th>Update Condition</th></tr></thead>
            <tbody>
              {tables.map((t) => (
                <tr key={t.id}>
                  <td><strong>{t.table_code}</strong><div className="text-xs text-muted">{t.label}</div></td>
                  <td>{t.capacity} seats</td>
                  <td><StatusBadge status={t.condition_status} /></td>
                  <td>
                    <div className="flex gap-1">
                      <select
                        className="form-select"
                        style={{ width: "auto", padding: "0.35rem 0.55rem", fontSize: "0.82rem" }}
                        value={pendingCond[t.id] || t.condition_status}
                        onChange={(e) => setPendingCond((prev) => ({ ...prev, [t.id]: e.target.value as TableCondition }))}
                      >
                        {(["Available", "Occupied", "Damaged", "Under Maintenance", "Unavailable"] as TableCondition[]).map((c) => <option key={c}>{c}</option>)}
                      </select>
                      <button
                        className="btn btn-outline btn-sm"
                        onClick={async () => {
                          const cond = pendingCond[t.id] || t.condition_status;
                          const res = await api.updateTableStatus(t.id, cond, `Updated to ${cond}`);
                          showToast(res.alert ? `Red alert raised for ${t.table_code}!` : `Status updated to ${cond}.`, res.alert ? "error" : "success");
                          await load();
                        }}
                      >
                        Update
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </AppShell>
  );
};

export const MarriageDetailsPage: React.FC = () => {
  const { wedding, setActiveWedding, showToast } = useAuth();
  const [stats, setStats] = useState<SeatingStats | null>(null);
  const [form, setForm] = useState<Wedding | null>(wedding);

  useEffect(() => {
    if (!wedding?.id) return;
    api.getWedding(wedding.id, "marriage").then((res) => {
      setStats(res.marriage_stats || null);
      setForm(res.wedding);
    });
  }, [wedding?.id]);

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form) return;
    const res = await api.updateWedding(form.id, {
      wedding_name: form.wedding_name,
      couple_names: form.couple_names,
      wedding_date: form.wedding_date,
      marriage_time: form.marriage_time,
      marriage_venue: form.marriage_venue,
      reception_time: form.reception_time,
      reception_venue: form.reception_venue,
      gift_notes: form.gift_notes,
    });
    setActiveWedding(res.wedding);
    showToast("Wedding & venue details saved!");
  };

  return (
    <AppShell>
      <div className="page-head">
        <div>
          <span className="eyebrow">Section 2 &middot; Marriage Ceremony</span>
          <h1 className="mt-2">Marriage Details &amp; Venue Configuration</h1>
        </div>
        <Link className="btn btn-primary btn-sm" to="/marriage/map">Open Marriage Seating Chart</Link>
      </div>
      {stats && (
        <div className="grid-3 mb-3">
          <div className="kpi-card"><div className="kpi-label">Marriage Capacity</div><div className="kpi-value">{stats.active_capacity}</div><div className="kpi-sub">{stats.occupied_seats} seated</div></div>
          <div className="kpi-card"><div className="kpi-label">Ceremony Arrived</div><div className="kpi-value" style={{ color: "var(--seat-green)" }}>{stats.arrived_guests}</div><div className="kpi-sub">{stats.not_arrived_guests} pending</div></div>
          <div className="kpi-card"><div className="kpi-label">Wheelchair Reserved</div><div className="kpi-value" style={{ color: "var(--seat-blue)" }}>{stats.wheelchair_required}</div><div className="kpi-sub">Of {stats.wheelchair_capacity} spaces</div></div>
        </div>
      )}
      {form && (
        <div className="card card-blush">
          <form onSubmit={save}>
            <div className="form-row">
              <div className="form-group"><label className="form-label">Wedding Name</label><input className="form-input" value={form.wedding_name} onChange={(e) => setForm({ ...form, wedding_name: e.target.value })} /></div>
              <div className="form-group"><label className="form-label">Couple's Names</label><input className="form-input" value={form.couple_names} onChange={(e) => setForm({ ...form, couple_names: e.target.value })} /></div>
            </div>
            <div className="form-row-3">
              <div className="form-group"><label className="form-label">Marriage Date</label><input className="form-input" type="date" value={form.wedding_date} onChange={(e) => setForm({ ...form, wedding_date: e.target.value })} /></div>
              <div className="form-group"><label className="form-label">Marriage Time</label><input className="form-input" value={form.marriage_time} onChange={(e) => setForm({ ...form, marriage_time: e.target.value })} /></div>
              <div className="form-group"><label className="form-label">Reception Time</label><input className="form-input" value={form.reception_time} onChange={(e) => setForm({ ...form, reception_time: e.target.value })} /></div>
            </div>
            <div className="form-row">
              <div className="form-group"><label className="form-label">Marriage Venue</label><input className="form-input" value={form.marriage_venue} onChange={(e) => setForm({ ...form, marriage_venue: e.target.value })} /></div>
              <div className="form-group"><label className="form-label">Reception Venue</label><input className="form-input" value={form.reception_venue} onChange={(e) => setForm({ ...form, reception_venue: e.target.value })} /></div>
            </div>
            <div className="form-group"><label className="form-label">Gift Preferences Note</label><input className="form-input" value={form.gift_notes} onChange={(e) => setForm({ ...form, gift_notes: e.target.value })} /></div>
            <button className="btn btn-primary" type="submit">Save Wedding &amp; Venue Details</button>
          </form>
        </div>
      )}
    </AppShell>
  );
};

export const AnnouncementsPage: React.FC = () => {
  const { wedding, showToast } = useAuth();
  const [items, setItems] = useState<AnnouncementItem[]>([]);
  const [eventType, setEventType] = useState<"marriage" | "reception" | "both">("marriage");
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");

  const load = useCallback(async () => {
    if (!wedding?.id) return;
    const res = await api.getAnnouncements(wedding.id);
    setItems(res.announcements);
  }, [wedding?.id]);

  useEffect(() => {
    load().catch((e) => showToast(e.message, "error"));
  }, [load, showToast]);

  const publish = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!wedding?.id) return;
    await api.createAnnouncement(wedding.id, { event_type: eventType, title: title.trim(), body: body.trim() });
    setTitle("");
    setBody("");
    showToast("Announcement published!");
    await load();
  };

  return (
    <AppShell>
      <div className="page-head">
        <div>
          <span className="eyebrow">Guest Updates</span>
          <h1 className="mt-2">Event Announcements</h1>
        </div>
      </div>
      <div className="grid-2">
        <div className="card card-gold">
          <h3 style={{ fontSize: "1.15rem" }} className="mb-2">Post New Announcement</h3>
          <form onSubmit={publish}>
            <div className="form-group"><label className="form-label">Event</label><select className="form-select" value={eventType} onChange={(e) => setEventType(e.target.value as "marriage" | "reception" | "both")}><option value="marriage">Marriage</option><option value="reception">Reception</option><option value="both">Both Events</option></select></div>
            <div className="form-group"><label className="form-label">Title</label><input className="form-input" required value={title} onChange={(e) => setTitle(e.target.value)} /></div>
            <div className="form-group"><label className="form-label">Message</label><textarea className="form-textarea" required value={body} onChange={(e) => setBody(e.target.value)} /></div>
            <button className="btn btn-primary" type="submit">Publish Announcement</button>
          </form>
        </div>
        <div className="card">
          <h3 style={{ fontSize: "1.15rem" }} className="mb-2">Published Updates</h3>
          {items.length ? items.map((a) => (
            <div key={a.id} className="flex items-center justify-between gap-2" style={{ padding: "0.65rem 0", borderBottom: "1px solid #EFE8DC" }}>
              <div><span className="badge badge-gold">{a.event_type}</span><div className="font-semibold text-sm mt-1">{a.title}</div><div className="text-xs text-muted">{a.body}</div></div>
              <button className="btn btn-danger btn-sm" onClick={async () => { await api.deleteAnnouncement(a.id); showToast("Deleted."); await load(); }}>Delete</button>
            </div>
          )) : <p className="text-sm text-muted">No announcements posted yet.</p>}
        </div>
      </div>
    </AppShell>
  );
};
