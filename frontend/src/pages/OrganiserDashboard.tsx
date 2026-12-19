import React, { useCallback, useEffect, useState } from 'react';
import {
  Accessibility,
  AlertOctagon,
  AlertTriangle,
  CheckCircle2,
  Copy,
  Crown,
  Menu,
  Plus,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  UserCheck,
  Users,
} from 'lucide-react';
import { AnimatePresence, motion } from 'framer-motion';
import { api } from '../api/client';
import { useAuth } from '../context/AuthContext';
import type { DashboardData, EventSection, GuestItem, TableItem } from '../types';
import { Sidebar, type NavRoute } from '../components/layout/Sidebar';
import { DashboardCharts } from '../components/dashboard/Charts';
import { InteractiveFloorPlan, getTableColorClasses } from '../components/seating/InteractiveFloorPlan';
import { LuxuryModal, StatusBadge } from '../components/ui/MotionPrimitives';
import { GuestsPage } from './reception/GuestsPage';
import { CheckInPage } from './reception/CheckInPage';
import {
  OverflowEmergencyPage,
  PriorityPage,
  SeatingAllocationPage,
  TableDamagePage,
  WheelchairPage,
} from './reception/SeatingPages';
import { MarriageAnnouncementsPage, MarriageDetailsPage } from './marriage/MarriagePages';
import { GiftIdeasPage } from './gifts/GiftIdeasPage';

export function OrganiserDashboard({ onSignOut }: { onSignOut: () => void }) {
  const { organiser, wedding, logoutOrganiser, refreshWedding } = useAuth();
  const [route, setRoute] = useState<NavRoute>('reception-overview');
  const [mobileMenu, setMobileMenu] = useState(false);

  const section: EventSection = route.startsWith('marriage-') ? 'MARRIAGE' : 'RECEPTION';

  const [dashboard, setDashboard] = useState<DashboardData | null>(null);
  const [guests, setGuests] = useState<GuestItem[]>([]);
  const [tables, setTables] = useState<TableItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedTable, setSelectedTable] = useState<TableItem | null>(null);
  const [toast, setToast] = useState<{ msg: string; tone: 'success' | 'error' } | null>(null);
  const [showAddTable, setShowAddTable] = useState(false);
  const [newTable, setNewTable] = useState({
    label: '',
    zone: 'Main Hall',
    capacity: 10,
    wheelchair_slots: 0,
    is_front_row: false,
    is_priority_zone: false,
  });

  const showToast = useCallback((msg: string, tone: 'success' | 'error' = 'success') => {
    setToast({ msg, tone });
    setTimeout(() => setToast(null), 4000);
  }, []);

  const fetchAll = useCallback(async () => {
    try {
      const [dash, gList, tList] = await Promise.all([
        api.getDashboard(section),
        api.listGuests({ event_section: section }),
        api.listTables(section),
      ]);
      setDashboard(dash);
      setGuests(gList);
      setTables(tList);
      if (selectedTable) {
        const updated = tList.find((t: TableItem) => t.id === selectedTable.id);
        setSelectedTable(updated || null);
      }
    } catch (err: any) {
      showToast(err.message || 'Failed to sync dashboard data', 'error');
    } finally {
      setLoading(false);
    }
  }, [section, selectedTable?.id]);

  useEffect(() => {
    fetchAll();
  }, [section]);

  const handleMoveGuest = async (guestId: number, fromTableId: number, toTableId: number) => {
    try {
      const res = await api.moveGuest({
        event_section: section,
        guest_id: guestId,
        from_table_id: fromTableId,
        to_table_id: toTableId,
      });
      showToast(`Moved ${res.moved_seats} seat(s) from ${res.from_table} to ${res.to_table}.`);
      await fetchAll();
    } catch (err: any) {
      showToast(err.message || 'Move blocked by seating rules', 'error');
    }
  };

  const handleCreateTable = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.createTable({
        event_section: section,
        label: newTable.label,
        zone: newTable.zone,
        capacity: Number(newTable.capacity),
        wheelchair_slots: Number(newTable.wheelchair_slots),
        is_front_row: newTable.is_front_row,
        is_priority_zone: newTable.is_priority_zone,
        is_accessible: Number(newTable.wheelchair_slots) > 0,
      });
      setShowAddTable(false);
      setNewTable({ label: '', zone: 'Main Hall', capacity: 10, wheelchair_slots: 0, is_front_row: false, is_priority_zone: false });
      await fetchAll();
      showToast('New table added to floor plan.');
    } catch (err: any) {
      showToast(err.message, 'error');
    }
  };

  const handleLogout = () => {
    logoutOrganiser();
    onSignOut();
  };

  const stats = dashboard?.stats;
  const damageAlerts = dashboard?.alerts?.damage_alerts || [];
  const overflowAlerts = dashboard?.alerts?.emergency_suggestions || [];

  const statCards = stats
    ? [
        { label: 'Registered Parties', value: stats.total_registered_guests, icon: <Users className="h-4 w-4 text-[#A47E3A]" />, accent: 'bg-[#FBF3E0]' },
        { label: 'Expected Attendees', value: stats.total_expected_attendees, icon: <Sparkles className="h-4 w-4 text-[#A47E3A]" />, accent: 'bg-[#FBF3E0]' },
        { label: 'Arrived Guests', value: stats.guests_arrived_headcount, icon: <UserCheck className="h-4 w-4 text-[#356945]" />, accent: 'bg-[#EAF5ED]' },
        { label: 'Not Yet Arrived', value: stats.guests_not_arrived_headcount, icon: <Users className="h-4 w-4 text-[#8A7B69]" />, accent: 'bg-[#F4EFE6]' },
        { label: 'Available Seats', value: stats.available_seats, icon: <CheckCircle2 className="h-4 w-4 text-[#356945]" />, accent: 'bg-[#EAF5ED]' },
        { label: 'Occupied Seats', value: stats.occupied_seats, icon: <Crown className="h-4 w-4 text-[#7A7269]" />, accent: 'bg-[#ECEAE7]' },
        { label: 'Wheelchair Required', value: `${stats.wheelchair_spaces_required}/${stats.wheelchair_spaces_reserved}`, icon: <Accessibility className="h-4 w-4 text-[#2F6189]" />, accent: 'bg-[#EBF2F8]' },
        { label: 'Emergency Reserve', value: stats.emergency_seats_available, icon: <ShieldAlert className="h-4 w-4 text-[#9D7B3B]" />, accent: 'bg-[#FBF3E0]' },
        { label: 'Additional / Overflow', value: stats.additional_guests, icon: <AlertTriangle className="h-4 w-4 text-[#B84A4A]" />, accent: stats.additional_guests > 0 ? 'bg-[#FCEBEB]' : 'bg-[#F4EFE6]' },
      ]
    : [];

  return (
    <div className="flex min-h-screen bg-[#FAF7F2]">
      <Sidebar
        activeRoute={route}
        onSelect={setRoute}
        weddingName={wedding?.wedding_name || 'WedWise Celebration'}
        organiserCode={wedding?.organiser_code || ''}
        damageAlertCount={damageAlerts.length}
        overflowAlertCount={overflowAlerts.length}
        onLogout={handleLogout}
        mobileOpen={mobileMenu}
        onCloseMobile={() => setMobileMenu(false)}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top Bar */}
        <header className="sticky top-0 z-20 flex flex-wrap items-center justify-between gap-3 border-b border-[#C5A059]/18 bg-[#FFFDFA]/90 px-4 py-3.5 backdrop-blur-md md:px-7">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileMenu(true)}
              className="rounded-xl border border-[#E2D8C7] bg-white p-2 text-[#3A3127] lg:hidden"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div>
              <div className="flex items-center gap-2">
                <span className="font-display text-2xl font-semibold leading-none text-[#3A3127]">
                  {wedding?.couple_names}
                </span>
                <StatusBadge
                  label={route === 'gift-ideas' ? 'GIFT IDEAS' : section}
                  tone={section === 'MARRIAGE' ? 'blush' : 'gold'}
                />
              </div>
              <div className="mt-0.5 text-[11px] text-[#7A6B5A]">
                Signed in as {organiser?.full_name} ·{' '}
                <button
                  onClick={() => {
                    if (wedding?.organiser_code) {
                      navigator.clipboard.writeText(wedding.organiser_code);
                      showToast(`Copied Wedding Code ${wedding.organiser_code}`);
                    }
                  }}
                  className="inline-flex items-center gap-1 font-mono font-semibold text-[#9D7B3B] hover:underline"
                >
                  {wedding?.organiser_code} <Copy className="h-3 w-3" />
                </button>
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={fetchAll}
              className="inline-flex items-center gap-1.5 rounded-full border border-[#E2D8C7] bg-white px-3.5 py-2 text-xs font-semibold text-[#5C4E3F] transition hover:bg-[#EFE9DD]"
            >
              <RefreshCw className="h-3.5 w-3.5" /> Refresh
            </button>
            <button
              onClick={() => setRoute('reception-ai')}
              className="champagne-btn inline-flex items-center gap-1.5 rounded-full px-4 py-2 text-xs font-semibold"
            >
              <Sparkles className="h-3.5 w-3.5" /> AI Seating
            </button>
          </div>
        </header>

        {/* Main Workspace Content */}
        <main className="mx-auto w-full max-w-[1380px] flex-1 space-y-5 p-4 md:p-7">
          {/* Immediate RED Damage Alert Banner */}
          {damageAlerts.length > 0 && route !== 'reception-damage' && (
            <div className="alert-pulse-red flex flex-wrap items-center justify-between gap-3 rounded-2xl border-2 border-[#B84A4A] bg-[#FCEBEB] px-5 py-3.5 text-[#7D2B2B]">
              <div className="flex items-center gap-3 text-sm font-semibold">
                <AlertOctagon className="h-5 w-5 shrink-0 text-[#B84A4A]" />
                <span>
                  RED ALERT: {damageAlerts.length} table(s) marked Damaged / Unavailable (
                  {damageAlerts.map((a) => `${a.table_code}: ${a.affected_guests_count} seated`).join(', ')}
                  ). Review reassignment before moving guests.
                </span>
              </div>
              <button
                onClick={() => setRoute('reception-damage')}
                className="rounded-full bg-[#B84A4A] px-4 py-1.5 text-xs font-semibold text-white"
              >
                Review Damage Alerts
              </button>
            </div>
          )}

          {/* Overflow Alert Banner */}
          {overflowAlerts.length > 0 && route !== 'reception-overflow' && (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#C5A059] bg-[#FBF3E0] px-5 py-3.5 text-[#6A4E16]">
              <div className="flex items-center gap-3 text-xs font-semibold sm:text-sm">
                <ShieldAlert className="h-5 w-5 shrink-0 text-[#9D7B3B]" />
                <span>
                  Overflow Detected: {stats?.unseated_headcount || 0} unseated attendee(s). Organiser approval needed to open emergency table(s).
                </span>
              </div>
              <button
                onClick={() => setRoute('reception-overflow')}
                className="champagne-btn rounded-full px-4 py-1.5 text-xs font-semibold"
              >
                Manage Emergency Seating
              </button>
            </div>
          )}

          {loading && !dashboard ? (
            <div className="py-20 text-center font-display text-2xl text-[#9D7B3B]">
              Preparing your celebration studio...
            </div>
          ) : (
            <>
              {route === 'reception-overview' && dashboard && (
                <div className="space-y-6">
                  {/* Reception Hero Strip */}
                  <div className="relative overflow-hidden rounded-3xl border border-[#C5A059]/25 shadow-md">
                    <img src="/images/reception-hero.jpg" alt="Reception" className="h-44 w-full object-cover" />
                    <div className="absolute inset-0 bg-gradient-to-r from-[#2E251C]/80 via-[#2E251C]/45 to-transparent" />
                    <div className="absolute inset-0 flex flex-col justify-end p-6 text-white">
                      <span className="text-[11px] font-bold uppercase tracking-[0.22em] text-[#DFC68F]">
                        Reception Overview &amp; Live Command
                      </span>
                      <h1 className="mt-1 font-display text-3xl font-semibold sm:text-4xl">
                        {wedding?.reception_venue}
                      </h1>
                      <p className="text-xs text-[#EFE9DD]">
                        {wedding?.reception_date} · {wedding?.reception_time}
                      </p>
                    </div>
                  </div>

                  {/* 9 Required Stat Cards */}
                  <div className="grid gap-3.5 sm:grid-cols-2 md:grid-cols-3">
                    {statCards.map((c) => (
                      <div key={c.label} className="luxury-card luxury-card-hover flex items-center justify-between p-4">
                        <div>
                          <div className="text-[11px] font-semibold uppercase tracking-wider text-[#7A6B5A]">
                            {c.label}
                          </div>
                          <div className="mt-1 font-display text-3xl font-semibold text-[#3A3127]">
                            {c.value}
                          </div>
                        </div>
                        <div className={`flex h-11 w-11 items-center justify-center rounded-2xl ${c.accent}`}>
                          {c.icon}
                        </div>
                      </div>
                    ))}
                  </div>

                  <DashboardCharts charts={dashboard.charts} />
                </div>
              )}

              {(route === 'reception-guests' || route === 'marriage-guests') && (
                <GuestsPage guests={guests} section={section} onRefresh={fetchAll} onToast={showToast} />
              )}

              {route === 'reception-checkin' && (
                <CheckInPage section="RECEPTION" onRefresh={fetchAll} onToast={showToast} />
              )}

              {route === 'reception-ai' && (
                <SeatingAllocationPage section="RECEPTION" guests={guests} tables={tables} onRefresh={fetchAll} onToast={showToast} />
              )}

              {(route === 'reception-map' || route === 'marriage-map') && (
                <div className="space-y-5">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <h2 className="font-display text-3xl font-semibold text-[#3A3127]">
                        {section === 'MARRIAGE' ? 'Marriage-Day Interactive Floor Plan' : 'Reception Interactive Seating Map'}
                      </h2>
                      <p className="text-xs text-[#6B5D4D]">
                        Separately configured venue map. Click any table to inspect individual seat numbers or drag a guest chip to reassign with live conflict validation.
                      </p>
                    </div>
                    <div className="flex gap-2">
                      <button
                        onClick={() => setShowAddTable(true)}
                        className="inline-flex items-center gap-1.5 rounded-full border border-[#C5A059]/45 bg-white px-4 py-2 text-xs font-semibold text-[#3A3127] hover:bg-[#FBF3E0]"
                      >
                        <Plus className="h-3.5 w-3.5" /> Add Table
                      </button>
                      <button
                        onClick={async () => {
                          try {
                            const res = await api.runAllocation(section, true, true);
                            showToast(`AI seated ${res.seated_count}/${res.total_expected_attendees} for ${section}.`);
                            await fetchAll();
                          } catch (err: any) {
                            showToast(err.message, 'error');
                          }
                        }}
                        className="champagne-btn inline-flex items-center gap-1.5 rounded-full px-4 py-2 text-xs font-semibold"
                      >
                        <Sparkles className="h-3.5 w-3.5" /> Auto-Arrange ({section})
                      </button>
                    </div>
                  </div>

                  <InteractiveFloorPlan
                    tables={tables}
                    section={section}
                    selectedTableId={selectedTable?.id}
                    onSelectTable={setSelectedTable}
                    onMoveGuest={handleMoveGuest}
                  />
                </div>
              )}

              {route === 'reception-tables' && (
                <div className="space-y-5">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <h2 className="font-display text-3xl font-semibold text-[#3A3127]">Table Availability</h2>
                      <p className="text-xs text-[#6B5D4D]">Live seat counts, wheelchair allocations, and table zones.</p>
                    </div>
                    <button onClick={() => setShowAddTable(true)} className="champagne-btn inline-flex items-center gap-1.5 rounded-full px-5 py-2 text-xs font-semibold">
                      <Plus className="h-4 w-4" /> Add New Table
                    </button>
                  </div>
                  <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                    {tables.map((t) => {
                      const cls = getTableColorClasses(t);
                      return (
                        <div key={t.id} onClick={() => setSelectedTable(t)} className={`cursor-pointer rounded-3xl border-2 p-5 transition hover:shadow-md ${cls.bg} ${cls.border}`}>
                          <div className="flex items-center justify-between">
                            <span className="font-mono text-xs font-bold">{t.table_code}</span>
                            <span className="rounded-full bg-white/90 px-2.5 py-0.5 text-xs font-bold">
                              {t.occupied_count}/{t.capacity}
                            </span>
                          </div>
                          <div className="mt-1 font-display text-xl font-semibold text-[#3A3127]">{t.label}</div>
                          <div className="mt-0.5 text-xs text-[#5C4E3F]">{t.zone}</div>
                          <div className="mt-3 flex flex-wrap gap-1.5">
                            <StatusBadge label={t.condition.replace('_', ' ')} tone={t.condition === 'AVAILABLE' ? 'green' : t.condition === 'OCCUPIED' ? 'gold' : 'red'} />
                            {t.wheelchair_slots > 0 && <StatusBadge label={`${t.wheelchair_slots} WC`} tone="blue" />}
                            {t.is_emergency && <StatusBadge label={t.is_active ? 'Emergency Active' : 'Reserve'} tone="gold" />}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}

              {route === 'reception-wheelchair' && (
                <WheelchairPage section={section} guests={guests} tables={tables} onRefresh={fetchAll} onToast={showToast} />
              )}

              {route === 'reception-priority' && (
                <PriorityPage section={section} guests={guests} tables={tables} onRefresh={fetchAll} onToast={showToast} />
              )}

              {route === 'reception-overflow' && (
                <OverflowEmergencyPage section={section} guests={guests} tables={tables} onRefresh={fetchAll} onToast={showToast} />
              )}

              {route === 'reception-damage' && (
                <TableDamagePage section={section} guests={guests} tables={tables} onRefresh={fetchAll} onToast={showToast} />
              )}

              {route === 'marriage-details' && (
                <MarriageDetailsPage onRefresh={refreshWedding} onToast={showToast} />
              )}

              {route === 'marriage-announcements' && (
                <MarriageAnnouncementsPage onToast={showToast} />
              )}

              {route === 'gift-ideas' && <GiftIdeasPage onToast={showToast} />}
            </>
          )}
        </main>
      </div>

      {/* Table Detail Drawer Modal */}
      <LuxuryModal
        open={Boolean(selectedTable)}
        onClose={() => setSelectedTable(null)}
        title={selectedTable ? `${selectedTable.table_code} — ${selectedTable.label}` : ''}
        subtitle={selectedTable ? `${selectedTable.zone} · ${selectedTable.occupied_count}/${selectedTable.capacity} seats occupied` : ''}
      >
        {selectedTable && (
          <div className="space-y-5">
            <div className="flex flex-wrap gap-2">
              <StatusBadge label={selectedTable.condition.replace('_', ' ')} tone={['DAMAGED', 'UNDER_MAINTENANCE', 'UNAVAILABLE'].includes(selectedTable.condition) ? 'red' : 'green'} />
              {selectedTable.is_front_row && <StatusBadge label="Front Row Priority" tone="gold" />}
              {selectedTable.wheelchair_slots > 0 && <StatusBadge label={`${selectedTable.wheelchair_slots} Wheelchair Reserved`} tone="blue" />}
              {selectedTable.is_emergency && <StatusBadge label={selectedTable.is_active ? 'Emergency Active' : 'Inactive Reserve'} tone="gold" />}
            </div>

            <div>
              <h4 className="mb-2 text-xs font-bold uppercase tracking-wider text-[#8A7B69]">Seat Map</h4>
              <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
                {selectedTable.seats.map((s) => (
                  <div
                    key={s.id}
                    className={`rounded-xl border px-3 py-2 text-xs ${
                      s.is_reserved_wheelchair
                        ? 'border-[#4D7EA8] bg-[#EBF2F8] text-[#23435E]'
                        : s.is_occupied
                          ? 'border-[#D8D1C6] bg-[#F2EFE9] text-[#3A3127]'
                          : 'border-[#BBDDC4] bg-[#EAF5ED] text-[#356945]'
                    }`}
                  >
                    <div className="font-bold">
                      Seat #{s.seat_number} {s.is_reserved_wheelchair ? '(WC)' : ''}
                    </div>
                    <div className="truncate text-[11px]">{s.occupant_name || 'Available'}</div>
                  </div>
                ))}
              </div>
            </div>

            <div>
              <h4 className="mb-2 text-xs font-bold uppercase tracking-wider text-[#8A7B69]">Assigned Guest Parties</h4>
              {selectedTable.assigned_guests.length > 0 ? (
                <div className="space-y-2">
                  {selectedTable.assigned_guests.map((g) => (
                    <div key={g.guest_id} className="flex items-center justify-between rounded-xl border border-[#EFE9DD] bg-[#FBF9F5] px-4 py-2.5 text-xs">
                      <div>
                        <div className="font-semibold text-[#3A3127]">{g.full_name}</div>
                        <div className="text-[#7A6B5A]">{g.mobile_number} · {g.invitation_id}</div>
                      </div>
                      <StatusBadge label={`${g.seats.length} seat(s)`} tone={g.is_priority ? 'gold' : 'neutral'} />
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs italic text-[#8A7B69]">No guests currently seated at this table.</p>
              )}
            </div>
          </div>
        )}
      </LuxuryModal>

      {/* Add Table Modal */}
      <LuxuryModal open={showAddTable} onClose={() => setShowAddTable(false)} title={`Add New ${section} Table`} maxWidth="max-w-md">
        <form onSubmit={handleCreateTable} className="space-y-4">
          <input required placeholder="Table Label (e.g. Royal Lotus)" value={newTable.label} onChange={(e) => setNewTable({ ...newTable, label: e.target.value })} className="ivory-input w-full px-3.5 py-2.5 text-sm" />
          <input placeholder="Zone (e.g. Main Hall, Garden Wing)" value={newTable.zone} onChange={(e) => setNewTable({ ...newTable, zone: e.target.value })} className="ivory-input w-full px-3.5 py-2.5 text-sm" />
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs text-[#6B5D4D]">Capacity</label>
              <input type="number" min={2} max={24} value={newTable.capacity} onChange={(e) => setNewTable({ ...newTable, capacity: Number(e.target.value) })} className="ivory-input w-full px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="mb-1 block text-xs text-[#6B5D4D]">Wheelchair Slots</label>
              <input type="number" min={0} max={6} value={newTable.wheelchair_slots} onChange={(e) => setNewTable({ ...newTable, wheelchair_slots: Number(e.target.value) })} className="ivory-input w-full px-3 py-2 text-sm" />
            </div>
          </div>
          <div className="flex gap-4 text-xs">
            <label className="flex items-center gap-2"><input type="checkbox" checked={newTable.is_front_row} onChange={(e) => setNewTable({ ...newTable, is_front_row: e.target.checked, is_priority_zone: e.target.checked })} className="accent-[#C5A059]" /> Front Row Priority</label>
          </div>
          <button type="submit" className="champagne-btn w-full rounded-full py-2.5 text-xs font-semibold">Add Table</button>
        </form>
      </LuxuryModal>

      {/* Toast Notifications */}
      <AnimatePresence>
        {toast && (
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 12 }}
            className={`fixed bottom-5 right-5 z-50 rounded-2xl border px-5 py-3 text-xs font-semibold shadow-xl ${
              toast.tone === 'error'
                ? 'border-[#EBC0C0] bg-[#FCEBEB] text-[#9E3535]'
                : 'border-[#BBDDC4] bg-[#EAF5ED] text-[#356945]'
            }`}
          >
            {toast.msg}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
