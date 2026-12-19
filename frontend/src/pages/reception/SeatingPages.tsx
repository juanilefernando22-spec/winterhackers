import React, { useEffect, useState } from 'react';
import {
  Accessibility,
  AlertOctagon,
  AlertTriangle,
  CheckCircle2,
  Crown,
  History,
  Lock,
  Plus,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  Wrench,
  XCircle,
} from 'lucide-react';
import { api } from '../../api/client';
import type { EventSection, GuestItem, TableItem } from '../../types';
import { LuxuryModal, StatusBadge } from '../../components/ui/MotionPrimitives';

interface CommonProps {
  section: EventSection;
  guests: GuestItem[];
  tables: TableItem[];
  onRefresh: () => Promise<void>;
  onToast: (msg: string, tone?: 'success' | 'error') => void;
}

/* ---------- AI SEATING ALLOCATION ENGINE PAGE ---------- */
export function SeatingAllocationPage({ section, guests, tables, onRefresh, onToast }: CommonProps) {
  const [running, setRunning] = useState(false);
  const [preserveLocked, setPreserveLocked] = useState(true);
  const [includeEmergency, setIncludeEmergency] = useState(true);
  const [lastResult, setLastResult] = useState<any>(null);
  const [logs, setLogs] = useState<any[]>([]);

  const [manualGuestId, setManualGuestId] = useState('');
  const [manualTableId, setManualTableId] = useState('');
  const [conflictInfo, setConflictInfo] = useState<any>(null);

  const loadLogs = async () => {
    try {
      setLogs(await api.getAuditLogs(25));
    } catch {}
  };

  useEffect(() => {
    loadLogs();
  }, [lastResult]);

  const handleRunAI = async () => {
    setRunning(true);
    try {
      const res = await api.runAllocation(section, preserveLocked, includeEmergency);
      setLastResult(res);
      await onRefresh();
      await loadLogs();
      onToast(`${res.engine}: Seated ${res.seated_count}/${res.total_expected_attendees} attendees.`);
    } catch (err: any) {
      onToast(err.message || 'AI Allocation failed', 'error');
    } finally {
      setRunning(false);
    }
  };

  const handleManualAssign = async (e: React.FormEvent) => {
    e.preventDefault();
    setConflictInfo(null);
    if (!manualGuestId || !manualTableId) return;
    try {
      const res = await api.manualAssign({
        event_section: section,
        guest_id: Number(manualGuestId),
        target_table_id: Number(manualTableId),
        lock_assignment: true,
      });
      onToast(`Manually locked guest to ${res.table_code} (${res.seat_count} seats).`);
      await onRefresh();
      await loadLogs();
    } catch (err: any) {
      setConflictInfo(err.detail || { message: err.message });
      onToast(err.message, 'error');
    }
  };

  const activeHealthy = tables.filter((t) => t.is_active && !['DAMAGED', 'UNDER_MAINTENANCE', 'UNAVAILABLE'].includes(t.condition));

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="font-display text-3xl font-semibold text-[#3A3127]">
            AI-Powered Smart Seating Engine ({section})
          </h2>
          <p className="text-xs text-[#6B5D4D]">
            Google OR-Tools CP-SAT constraint optimisation respecting capacity, family grouping, wheelchair reservations, priority zones, and table health.
          </p>
        </div>
        <button
          onClick={handleRunAI}
          disabled={running}
          className="champagne-btn inline-flex items-center justify-center gap-2 rounded-full px-6 py-3 text-sm font-semibold"
        >
          {running ? <RefreshCw className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
          {running ? 'Optimising Seating...' : 'Run AI Seating Allocation'}
        </button>
      </div>

      {/* Solver Options */}
      <div className="luxury-card flex flex-wrap items-center gap-6 p-5 text-xs font-medium text-[#3A3127]">
        <label className="flex cursor-pointer items-center gap-2">
          <input type="checkbox" checked={preserveLocked} onChange={(e) => setPreserveLocked(e.target.checked)} className="h-4 w-4 accent-[#C5A059]" />
          <Lock className="h-3.5 w-3.5 text-[#A47E3A]" /> Preserve manually locked assignments
        </label>
        <label className="flex cursor-pointer items-center gap-2">
          <input type="checkbox" checked={includeEmergency} onChange={(e) => setIncludeEmergency(e.target.checked)} className="h-4 w-4 accent-[#C5A059]" />
          <ShieldAlert className="h-3.5 w-3.5 text-[#A47E3A]" /> Include organiser-approved emergency tables
        </label>
      </div>

      {/* Result Summary */}
      {lastResult && (
        <div className="luxury-card border-2 border-[#C5A059]/35 bg-gradient-to-r from-[#FFFDFA] to-[#FBF3E0]/55 p-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="font-display text-2xl font-semibold text-[#3A3127]">
              Latest Optimisation Report
            </h3>
            <StatusBadge label={lastResult.engine} tone="gold" />
          </div>
          <div className="mt-4 grid gap-3 sm:grid-cols-4">
            <div className="rounded-2xl bg-white p-3.5 text-center shadow-2xs">
              <div className="text-[11px] text-[#7A6B5A]">Expected</div>
              <div className="font-display text-3xl font-semibold">{lastResult.total_expected_attendees}</div>
            </div>
            <div className="rounded-2xl bg-[#EAF5ED] p-3.5 text-center">
              <div className="text-[11px] text-[#356945]">Seated Safely</div>
              <div className="font-display text-3xl font-semibold text-[#356945]">{lastResult.seated_count}</div>
            </div>
            <div className="rounded-2xl bg-[#FBF3E0] p-3.5 text-center">
              <div className="text-[11px] text-[#8E6B24]">Locked Preserved</div>
              <div className="font-display text-3xl font-semibold text-[#8E6B24]">{lastResult.locked_preserved_seats}</div>
            </div>
            <div className="rounded-2xl bg-[#FCEBEB] p-3.5 text-center">
              <div className="text-[11px] text-[#9E3535]">Overflow Unseated</div>
              <div className="font-display text-3xl font-semibold text-[#9E3535]">{lastResult.overflow_count}</div>
            </div>
          </div>
          {lastResult.conflicts?.length > 0 && (
            <div className="mt-4 space-y-1.5 rounded-2xl border border-[#EBC0C0] bg-[#FCEBEB] p-4 text-xs text-[#9E3535]">
              <div className="font-bold">Conflicts &amp; Capacity Alerts:</div>
              {lastResult.conflicts.map((c: string, i: number) => (
                <div key={i}>• {c}</div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Manual Override with Conflict Prevention */}
      <div className="luxury-card p-6">
        <h3 className="font-display text-2xl font-semibold text-[#3A3127]">
          Manual Override &amp; Conflict Prevention
        </h3>
        <p className="mb-4 text-xs text-[#6B5D4D]">
          Override AI decisions safely. The system blocks double-booking, over-capacity tables, and stealing reserved wheelchair spaces, and suggests alternatives automatically.
        </p>
        <form onSubmit={handleManualAssign} className="grid gap-3 md:grid-cols-12">
          <select value={manualGuestId} onChange={(e) => setManualGuestId(e.target.value)} required className="ivory-input px-3.5 py-2.5 text-xs md:col-span-5">
            <option value="">Select guest party...</option>
            {guests.map((g) => (
              <option key={g.id} value={g.id}>
                {g.full_name} ({g.attendees_count} seats{g.accessibility?.wheelchair_users_count ? `, ${g.accessibility.wheelchair_users_count} WC` : ''})
              </option>
            ))}
          </select>
          <select value={manualTableId} onChange={(e) => setManualTableId(e.target.value)} required className="ivory-input px-3.5 py-2.5 text-xs md:col-span-4">
            <option value="">Select target healthy table...</option>
            {activeHealthy.map((t) => (
              <option key={t.id} value={t.id}>
                {t.table_code} — {t.label} ({t.available_count} free / {t.wheelchair_reserved_free} WC free)
              </option>
            ))}
          </select>
          <button type="submit" className="rounded-xl bg-[#3A3127] px-4 py-2.5 text-xs font-semibold text-white hover:bg-[#2A231B] md:col-span-3">
            Assign &amp; Lock Seat
          </button>
        </form>

        {conflictInfo && (
          <div className="mt-4 rounded-2xl border border-[#EBC0C0] bg-[#FCEBEB] p-4 text-xs text-[#9E3535]">
            <div className="font-bold">{conflictInfo.message}</div>
            {conflictInfo.suggested_alternatives?.length > 0 && (
              <div className="mt-2">
                <strong>Suggested alternative tables:</strong>{' '}
                {conflictInfo.suggested_alternatives.map((a: any) => `${a.table_code} (${a.free_regular} std, ${a.free_wc} WC free)`).join(' · ')}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Audit Log */}
      <div className="luxury-card p-6">
        <div className="mb-3 flex items-center gap-2">
          <History className="h-5 w-5 text-[#A47E3A]" />
          <h3 className="font-display text-2xl font-semibold text-[#3A3127]">Seating Change Audit Trail</h3>
        </div>
        <div className="max-h-72 space-y-2 overflow-y-auto pr-1">
          {logs.map((l) => (
            <div key={l.id} className="flex flex-wrap items-start justify-between gap-2 rounded-xl border border-[#EFE9DD] bg-[#FBF9F5] px-4 py-2.5 text-xs">
              <div>
                <span className="font-semibold text-[#A47E3A]">{l.action}</span>{' '}
                <span className="text-[#3A3127]">{l.details}</span>
              </div>
              <span className="text-[10px] text-[#8A7B69]">{l.actor}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

/* ---------- PRIORITY SEATING PAGE ---------- */
export function PriorityPage({ guests, onRefresh, onToast }: CommonProps) {
  const handleDecision = async (g: GuestItem, isPriority: boolean) => {
    try {
      await api.togglePriority(g.id, isPriority, isPriority ? (g.priority_reason || 'Organiser Priority') : '');
      await onRefresh();
      onToast(`${g.full_name}: Priority set to ${isPriority ? 'YES (Front Row)' : 'NO (Standard)'}.`);
    } catch (err: any) {
      onToast(err.message, 'error');
    }
  };

  return (
    <div className="space-y-5">
      <div>
        <h2 className="font-display text-3xl font-semibold text-[#3A3127]">Priority Seating Control</h2>
        <p className="text-xs text-[#6B5D4D]">
          Decide which guests receive front-row or easily accessible tables. Re-run the AI Engine afterward to apply changes automatically.
        </p>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        {guests.map((g) => (
          <div key={g.id} className={`luxury-card p-5 ${g.is_priority ? 'ring-2 ring-[#C5A059]/40' : ''}`}>
            <div className="flex items-start justify-between gap-3">
              <div>
                <div className="flex items-center gap-2 font-display text-xl font-semibold text-[#3A3127]">
                  {g.is_priority && <Crown className="h-4 w-4 text-[#C5A059]" />}
                  {g.full_name}
                </div>
                <div className="text-xs text-[#6B5D4D]">
                  {g.invitation_id} · {g.attendees_count} attendees · {g.family_group_name || 'Individual'}
                </div>
                {g.accessibility?.requires_accessibility && (
                  <div className="mt-1.5">
                    <StatusBadge label={`Wheelchair Users: ${g.accessibility.wheelchair_users_count}`} tone="blue" />
                  </div>
                )}
              </div>
              <span className="font-mono text-xs font-semibold text-[#8A7B69]">
                {g.assigned_tables?.map((t) => t.table_code).join(', ') || 'Unseated'}
              </span>
            </div>

            <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-[#EFE9DD] pt-3">
              <span className="text-xs font-semibold text-[#5C4E3F]">
                Should this guest receive priority seating?
              </span>
              <div className="flex gap-2">
                <button
                  onClick={() => handleDecision(g, true)}
                  className={`rounded-full border px-4 py-1 text-xs font-semibold transition ${
                    g.is_priority ? 'border-[#C5A059] bg-[#C5A059] text-white' : 'border-[#E2D8C7] bg-white text-[#6B5D4D]'
                  }`}
                >
                  Yes
                </button>
                <button
                  onClick={() => handleDecision(g, false)}
                  className={`rounded-full border px-4 py-1 text-xs font-semibold transition ${
                    !g.is_priority ? 'border-[#3A3127] bg-[#3A3127] text-white' : 'border-[#E2D8C7] bg-white text-[#6B5D4D]'
                  }`}
                >
                  No
                </button>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

/* ---------- WHEELCHAIR ACCESSIBILITY PAGE ---------- */
export function WheelchairPage({ guests, tables }: CommonProps) {
  const wcGuests = guests.filter((g) => g.accessibility?.requires_accessibility);
  const wcTables = tables.filter((t) => t.wheelchair_slots > 0);
  const totalWcReserved = wcTables.reduce((s, t) => s + t.wheelchair_slots, 0);
  const totalWcNeeded = wcGuests.reduce((s, g) => s + (g.accessibility?.wheelchair_users_count || 0), 0);

  return (
    <div className="space-y-6">
      <div>
        <h2 className="font-display text-3xl font-semibold text-[#3A3127]">
          Wheelchair &amp; Accessibility Seating
        </h2>
        <p className="text-xs text-[#6B5D4D]">
          Reserved wheelchair spaces are strictly protected from standard seating and positioned beside wide, step-free entrance pathways.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <div className="luxury-card p-5">
          <div className="text-xs font-semibold text-[#2F6189]">Wheelchair Spaces Needed</div>
          <div className="mt-1 font-display text-4xl font-semibold text-[#23435E]">{totalWcNeeded}</div>
        </div>
        <div className="luxury-card p-5">
          <div className="text-xs font-semibold text-[#356945]">Reserved Spaces Configured</div>
          <div className="mt-1 font-display text-4xl font-semibold text-[#356945]">{totalWcReserved}</div>
        </div>
        <div className="luxury-card p-5">
          <div className="text-xs font-semibold text-[#9D7B3B]">Accessible Tables</div>
          <div className="mt-1 font-display text-4xl font-semibold text-[#3A3127]">{wcTables.length}</div>
        </div>
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <div className="luxury-card p-6">
          <h3 className="font-display text-2xl font-semibold text-[#3A3127]">Registered Accessibility Requests</h3>
          <div className="mt-4 space-y-3">
            {wcGuests.map((g) => (
              <div key={g.id} className="rounded-2xl border border-[#BDD3E5] bg-[#EBF2F8]/60 p-4">
                <div className="flex items-start justify-between">
                  <div>
                    <div className="flex items-center gap-2 font-semibold text-[#23435E]">
                      <Accessibility className="h-4 w-4 text-[#2F6189]" />
                      {g.full_name}
                    </div>
                    <div className="mt-1 text-xs text-[#3C5C77]">
                      Wheelchair users: <strong>{g.accessibility.wheelchair_users_count}</strong> · Assistance needed: <strong>{g.accessibility.assistance_needed_count}</strong>
                    </div>
                    {g.accessibility.affected_guest_names && (
                      <div className="mt-1 text-xs text-[#3C5C77]">Guests: {g.accessibility.affected_guest_names}</div>
                    )}
                    {g.accessibility.additional_requirements && (
                      <div className="mt-1 text-xs italic text-[#2F6189]">"{g.accessibility.additional_requirements}"</div>
                    )}
                  </div>
                  <StatusBadge label={g.assigned_tables?.[0]?.table_code || 'Pending'} tone="blue" />
                </div>
              </div>
            ))}
            {wcGuests.length === 0 && (
              <p className="text-sm text-[#7A6B5A]">No wheelchair requests registered yet.</p>
            )}
          </div>
        </div>

        <div className="luxury-card p-6">
          <h3 className="font-display text-2xl font-semibold text-[#3A3127]">Protected Accessible Tables</h3>
          <div className="mt-4 space-y-3">
            {wcTables.map((t) => (
              <div key={t.id} className="flex items-center justify-between rounded-2xl border border-[#EFE9DD] bg-[#FBF9F5] p-4">
                <div>
                  <div className="font-semibold text-[#3A3127]">{t.table_code} — {t.label}</div>
                  <div className="text-xs text-[#6B5D4D]">{t.zone} · Total Capacity {t.capacity}</div>
                </div>
                <div className="text-right">
                  <StatusBadge label={`${t.wheelchair_slots} WC Reserved`} tone="blue" />
                  <div className="mt-1 text-[11px] text-[#6B5D4D]">{t.wheelchair_reserved_free} WC slot(s) free</div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

/* ---------- OVERFLOW & EMERGENCY SEATING PAGE ---------- */
export function OverflowEmergencyPage({ section, onRefresh, onToast }: CommonProps) {
  const [status, setStatus] = useState<any>(null);
  const [showAdd, setShowAdd] = useState(false);
  const [newTable, setNewTable] = useState({ label: 'Overflow Pavilion', capacity: 8, wheelchair_slots: 0, is_emergency: true });

  const load = async () => {
    try {
      setStatus(await api.getEmergencyStatus(section));
    } catch {}
  };

  useEffect(() => {
    load();
  }, [section]);

  const decide = async (id: number, decision: 'APPROVED' | 'REJECTED') => {
    try {
      const res = await api.decideEmergency(id, decision);
      onToast(
        decision === 'APPROVED'
          ? `Approved! Emergency table ${res.activated_table || ''} activated & AI seating updated.`
          : 'Emergency suggestion rejected.',
      );
      await load();
      await onRefresh();
    } catch (err: any) {
      onToast(err.message, 'error');
    }
  };

  const toggleTable = async (tableId: number, activate: boolean) => {
    try {
      await api.toggleEmergencyTable(tableId, activate);
      onToast(activate ? 'Emergency table activated. Run AI Engine to seat overflow guests.' : 'Emergency table closed.');
      await load();
      await onRefresh();
    } catch (err: any) {
      onToast(err.message, 'error');
    }
  };

  const createEmergencyTable = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.createTable({
        event_section: section,
        label: newTable.label,
        zone: 'Emergency Wing',
        capacity: Number(newTable.capacity),
        wheelchair_slots: Number(newTable.wheelchair_slots),
        is_emergency: true,
        shape: 'RECT',
      });
      setShowAdd(false);
      await load();
      await onRefresh();
      onToast('New emergency reserve table added.');
    } catch (err: any) {
      onToast(err.message, 'error');
    }
  };

  if (!status) return <div className="p-6 text-sm text-[#8A7B69]">Loading overflow status...</div>;

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="font-display text-3xl font-semibold text-[#3A3127]">
            Emergency &amp; Overflow Seating
          </h2>
          <p className="text-xs text-[#6B5D4D]">
            Automatically detects when attendees exceed normal hall capacity. Emergency tables require explicit organiser approval.
          </p>
        </div>
        <button onClick={() => setShowAdd(true)} className="champagne-btn inline-flex items-center gap-2 rounded-full px-5 py-2.5 text-xs font-semibold">
          <Plus className="h-4 w-4" /> Add Emergency Table
        </button>
      </div>

      {status.overflow_over_active > 0 && (
        <div className="flex items-start gap-3 rounded-2xl border-2 border-[#C5A059] bg-[#FBF3E0] p-5 text-[#6A4E16] shadow-sm">
          <AlertTriangle className="mt-0.5 h-6 w-6 shrink-0 text-[#9D7B3B]" />
          <div>
            <div className="font-bold">
              Overflow Alert: {status.overflow_over_active} attendee(s) exceed active seating capacity!
            </div>
            <p className="mt-0.5 text-xs">
              Expected attendees: {status.total_expected_attendees} · Normal capacity: {status.normal_capacity} · Active emergency seats: {status.active_emergency_capacity}.
              {status.venue_shortfall > 0 && ` CRITICAL: Venue is short by ${status.venue_shortfall} physical seats even with reserve tables!`}
            </p>
          </div>
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-4">
        <div className="luxury-card p-4">
          <div className="text-[11px] text-[#7A6B5A]">Expected Attendees</div>
          <div className="font-display text-3xl font-semibold text-[#3A3127]">{status.total_expected_attendees}</div>
        </div>
        <div className="luxury-card p-4">
          <div className="text-[11px] text-[#7A6B5A]">Normal Table Seats</div>
          <div className="font-display text-3xl font-semibold text-[#3A3127]">{status.normal_capacity}</div>
        </div>
        <div className="luxury-card p-4">
          <div className="text-[11px] text-[#356945]">Active Emergency</div>
          <div className="font-display text-3xl font-semibold text-[#356945]">{status.active_emergency_capacity}</div>
        </div>
        <div className="luxury-card p-4">
          <div className="text-[11px] text-[#9D7B3B]">Reserve Inactive</div>
          <div className="font-display text-3xl font-semibold text-[#9D7B3B]">{status.reserve_emergency_capacity}</div>
        </div>
      </div>

      {/* Pending Suggestions */}
      <div className="luxury-card p-6">
        <h3 className="font-display text-2xl font-semibold text-[#3A3127]">
          Emergency Table Suggestions
        </h3>
        <div className="mt-4 space-y-3">
          {status.suggestions.map((s: any) => (
            <div key={s.id} className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-[#C5A059]/30 bg-[#FBF9F5] p-4">
              <div>
                <div className="text-sm font-medium text-[#3A3127]">{s.message}</div>
                <div className="mt-1 text-[11px] text-[#7A6B5A]">
                  Status: <strong className="uppercase">{s.status}</strong> · Seats needed: {s.seats_needed}
                </div>
              </div>
              {s.status === 'PENDING' ? (
                <div className="flex gap-2">
                  <button
                    onClick={() => decide(s.id, 'APPROVED')}
                    className="inline-flex items-center gap-1 rounded-full bg-[#5A8F69] px-4 py-1.5 text-xs font-semibold text-white hover:bg-[#497856]"
                  >
                    <CheckCircle2 className="h-3.5 w-3.5" /> Approve &amp; Seat
                  </button>
                  <button
                    onClick={() => decide(s.id, 'REJECTED')}
                    className="inline-flex items-center gap-1 rounded-full border border-[#EBC0C0] bg-white px-4 py-1.5 text-xs font-semibold text-[#9E3535]"
                  >
                    <XCircle className="h-3.5 w-3.5" /> Reject
                  </button>
                </div>
              ) : (
                <StatusBadge label={s.status} tone={s.status === 'APPROVED' ? 'green' : 'red'} />
              )}
            </div>
          ))}
          {status.suggestions.length === 0 && (
            <p className="text-sm text-[#7A6B5A]">No emergency suggestions currently pending.</p>
          )}
        </div>
      </div>

      {/* Emergency Reserve Tables */}
      <div className="luxury-card p-6">
        <h3 className="font-display text-2xl font-semibold text-[#3A3127]">Emergency Tables Control</h3>
        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          {status.emergency_tables.map((t: any) => (
            <div key={t.id} className="flex items-center justify-between rounded-2xl border border-[#EFE9DD] bg-white p-4">
              <div>
                <div className="font-mono text-xs font-bold text-[#9D7B3B]">{t.table_code}</div>
                <div className="font-display text-lg font-semibold text-[#3A3127]">{t.label}</div>
                <div className="text-xs text-[#6B5D4D]">{t.occupied}/{t.capacity} seats assigned · WC: {t.wheelchair_slots}</div>
              </div>
              <button
                onClick={() => toggleTable(t.id, !t.is_active)}
                className={`rounded-full px-4 py-1.5 text-xs font-semibold transition ${
                  t.is_active
                    ? 'border border-[#EBC0C0] bg-[#FCEBEB] text-[#9E3535]'
                    : 'champagne-btn'
                }`}
              >
                {t.is_active ? 'Close Table' : 'Activate'}
              </button>
            </div>
          ))}
        </div>
      </div>

      <LuxuryModal open={showAdd} onClose={() => setShowAdd(false)} title="Add Emergency Reserve Table" maxWidth="max-w-md">
        <form onSubmit={createEmergencyTable} className="space-y-4">
          <input required placeholder="Table Label" value={newTable.label} onChange={(e) => setNewTable({ ...newTable, label: e.target.value })} className="ivory-input w-full px-3.5 py-2.5 text-sm" />
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs text-[#6B5D4D]">Seats</label>
              <input type="number" min={2} max={20} value={newTable.capacity} onChange={(e) => setNewTable({ ...newTable, capacity: Number(e.target.value) })} className="ivory-input w-full px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="mb-1 block text-xs text-[#6B5D4D]">WC Slots</label>
              <input type="number" min={0} max={4} value={newTable.wheelchair_slots} onChange={(e) => setNewTable({ ...newTable, wheelchair_slots: Number(e.target.value) })} className="ivory-input w-full px-3 py-2 text-sm" />
            </div>
          </div>
          <button type="submit" className="champagne-btn w-full rounded-full py-2.5 text-xs font-semibold">Create Reserve Table</button>
        </form>
      </LuxuryModal>
    </div>
  );
}

/* ---------- PHYSICAL TABLE DAMAGE ALERT & CONDITION PAGE ---------- */
export function TableDamagePage({ section, tables, onRefresh, onToast }: CommonProps) {
  const [reports, setReports] = useState<any[]>([]);
  const [reasonMap, setReasonMap] = useState<Record<number, string>>({});

  const loadReports = async () => {
    try {
      setReports(await api.listDamageReports(section));
    } catch {}
  };

  useEffect(() => {
    loadReports();
  }, [section]);

  const changeCondition = async (tableId: number, condition: string) => {
    try {
      const res = await api.updateTableCondition(tableId, {
        condition,
        reason: reasonMap[tableId] || `Updated to ${condition.replace('_', ' ')}`,
      });
      await onRefresh();
      await loadReports();
      if (res.alert_created) {
        onToast(`RED ALERT: Table flagged ${condition}. Review validated reassignment plan below.`, 'error');
      } else {
        onToast(`Table condition updated to ${condition}.`);
      }
    } catch (err: any) {
      onToast(err.message, 'error');
    }
  };

  const approveMove = async (tableId: number) => {
    try {
      const res = await api.approveReassignment(tableId, section);
      onToast(`Approved! Safely reassigned ${res.moved_seats} seat(s).`);
      await onRefresh();
      await loadReports();
    } catch (err: any) {
      onToast(err.message, 'error');
    }
  };

  const openAlerts = reports.filter((r) => r.status === 'OPEN');

  return (
    <div className="space-y-6">
      <div>
        <h2 className="font-display text-3xl font-semibold text-[#3A3127]">
          Physical Table Condition &amp; Damage Alerts
        </h2>
        <p className="text-xs text-[#6B5D4D]">
          When a table is marked Damaged, Under Maintenance, or Unavailable, guests are NEVER moved automatically—review and approve the validated replacement plan below.
        </p>
      </div>

      {/* Active Red Alert Cards */}
      {openAlerts.length > 0 && (
        <div className="space-y-4">
          {openAlerts.map((r) => (
            <div key={r.id} className="alert-pulse-red rounded-3xl border-2 border-[#B84A4A] bg-[#FCEBEB] p-6">
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div className="flex items-start gap-3">
                  <AlertOctagon className="mt-0.5 h-7 w-7 shrink-0 text-[#B84A4A]" />
                  <div>
                    <div className="text-xs font-bold uppercase tracking-wider text-[#9E3535]">
                      Immediate Table Damage Alert — Approval Required
                    </div>
                    <h3 className="font-display text-2xl font-semibold text-[#5C1F1F]">
                      Table {r.table_code} ({r.table_label}) — {r.new_condition.replace('_', ' ')}
                    </h3>
                    <p className="mt-1 text-xs text-[#7D2B2B]">
                      {r.reason} · Affected assigned seats: <strong>{r.affected_guests_count}</strong>
                    </p>
                  </div>
                </div>
                <button
                  onClick={() => approveMove(r.table_id)}
                  className="rounded-full bg-[#B84A4A] px-5 py-2.5 text-xs font-semibold text-white shadow-sm hover:bg-[#9E3535]"
                >
                  Approve Validated Reassignment
                </button>
              </div>

              {r.recommended_plan?.affected_guests?.length > 0 && (
                <div className="mt-4 grid gap-2 sm:grid-cols-2">
                  {r.recommended_plan.affected_guests.map((m: any) => (
                    <div key={m.guest_id} className="flex items-center justify-between rounded-xl bg-white/90 px-3.5 py-2 text-xs">
                      <span className="font-semibold text-[#3A3127]">
                        {m.guest_name} ({m.seats_moving} seat{m.wheelchair_seats ? `, ${m.wheelchair_seats} WC` : ''})
                      </span>
                      <span className={m.status === 'READY' ? 'font-mono font-bold text-[#356945]' : 'font-bold text-[#B84A4A]'}>
                        → {m.target_table_code || 'Needs Emergency'}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {/* Table Monitoring Grid */}
      <div className="grid gap-4 md:grid-cols-2">
        {tables.map((t) => {
          const isBad = ['DAMAGED', 'UNDER_MAINTENANCE', 'UNAVAILABLE'].includes(t.condition);
          return (
            <div key={t.id} className={`luxury-card p-5 ${isBad ? 'border-[#B84A4A] bg-[#FCEBEB]/45' : ''}`}>
              <div className="flex items-start justify-between">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs font-bold text-[#3A3127]">{t.table_code}</span>
                    <StatusBadge
                      label={t.condition.replace('_', ' ')}
                      tone={isBad ? 'red' : t.occupied_count > 0 ? 'gold' : 'green'}
                    />
                  </div>
                  <div className="mt-1 font-display text-xl font-semibold text-[#3A3127]">{t.label}</div>
                  <div className="text-xs text-[#6B5D4D]">
                    {t.zone} · {t.occupied_count}/{t.capacity} seats occupied
                  </div>
                </div>
                <Wrench className={`h-5 w-5 ${isBad ? 'text-[#B84A4A]' : 'text-[#A0907E]'}`} />
              </div>

              <input
                value={reasonMap[t.id] || ''}
                onChange={(e) => setReasonMap((p) => ({ ...p, [t.id]: e.target.value }))}
                placeholder="Optional note (e.g. broken leg, linen spill)..."
                className="ivory-input mt-3 w-full px-3 py-1.5 text-xs"
              />

              <div className="mt-3 flex flex-wrap gap-1.5">
                {['AVAILABLE', 'DAMAGED', 'UNDER_MAINTENANCE', 'UNAVAILABLE'].map((cond) => (
                  <button
                    key={cond}
                    onClick={() => changeCondition(t.id, cond)}
                    className={`rounded-full border px-3 py-1 text-[11px] font-semibold transition ${
                      t.condition === cond
                        ? cond === 'AVAILABLE'
                          ? 'border-[#5A8F69] bg-[#5A8F69] text-white'
                          : 'border-[#B84A4A] bg-[#B84A4A] text-white'
                        : 'border-[#E2D8C7] bg-white text-[#5C4E3F] hover:bg-[#EFE9DD]'
                    }`}
                  >
                    {cond.replace('_', ' ')}
                  </button>
                ))}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
