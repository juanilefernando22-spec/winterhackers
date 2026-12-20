import React, { useMemo, useState } from 'react';
import {
  Accessibility,
  Crown,
  Edit3,
  Plus,
  QrCode,
  Search,
  Trash2,
  UserPlus,
} from 'lucide-react';
import { api } from '../../api/client';
import type { EventSection, GuestItem } from '../../types';
import { LuxuryModal, StatusBadge } from '../../components/ui/MotionPrimitives';

interface GuestsPageProps {
  guests: GuestItem[];
  section: EventSection;
  onRefresh: () => Promise<void>;
  onToast: (msg: string, tone?: 'success' | 'error') => void;
}

export function GuestsPage({ guests, section, onRefresh, onToast }: GuestsPageProps) {
  const [search, setSearch] = useState('');
  const [attFilter, setAttFilter] = useState('ALL');
  const [prioFilter, setPrioFilter] = useState('ALL');
  const [wcFilter, setWcFilter] = useState('ALL');
  const [sortBy, setSortBy] = useState<'name' | 'attendees' | 'priority' | 'wheelchair'>('name');

  const [editingGuest, setEditingGuest] = useState<GuestItem | null>(null);
  const [editForm, setEditForm] = useState<any>({});
  const [showWalkIn, setShowWalkIn] = useState(false);
  const [walkInForm, setWalkInForm] = useState({
    full_name: '',
    mobile_number: '',
    attendees_count: 2,
    family_group_name: '',
    food_preference: 'Vegetarian',
    requires_accessibility: false,
    wheelchair_users_count: 1,
    is_priority: false,
    auto_check_in: true,
  });
  const [qrGuest, setQrGuest] = useState<GuestItem | null>(null);

  const filtered = useMemo(() => {
    let list = [...guests];
    if (section === 'MARRIAGE') list = list.filter((g) => g.attending_marriage);
    if (search.trim()) {
      const q = search.toLowerCase();
      list = list.filter(
        (g) =>
          g.full_name.toLowerCase().includes(q) ||
          g.invitation_id.toLowerCase().includes(q) ||
          g.registration_id.toLowerCase().includes(q) ||
          g.mobile_number.toLowerCase().includes(q) ||
          (g.family_group_name || '').toLowerCase().includes(q),
      );
    }
    if (attFilter !== 'ALL') {
      list = list.filter((g) =>
        (section === 'MARRIAGE' ? g.marriage_attendance_status : g.attendance_status) === attFilter,
      );
    }
    if (prioFilter !== 'ALL') {
      list = list.filter((g) => g.is_priority === (prioFilter === 'YES'));
    }
    if (wcFilter !== 'ALL') {
      list = list.filter((g) => Boolean(g.accessibility?.requires_accessibility) === (wcFilter === 'YES'));
    }

    list.sort((a, b) => {
      if (sortBy === 'attendees') return b.attendees_count - a.attendees_count;
      if (sortBy === 'priority') return Number(b.is_priority) - Number(a.is_priority);
      if (sortBy === 'wheelchair') {
        return (b.accessibility?.wheelchair_users_count || 0) - (a.accessibility?.wheelchair_users_count || 0);
      }
      return a.full_name.localeCompare(b.full_name);
    });
    return list;
  }, [guests, section, search, attFilter, prioFilter, wcFilter, sortBy]);

  const openEdit = (g: GuestItem) => {
    setEditingGuest(g);
    setEditForm({
      full_name: g.full_name,
      mobile_number: g.mobile_number,
      attendees_count: g.attendees_count,
      family_members_count: g.family_members_count,
      family_group_name: g.family_group_name,
      food_preference: g.food_preference,
      seating_preference: g.seating_preference,
      is_priority: g.is_priority,
      priority_reason: g.priority_reason,
      attendance_status: g.attendance_status,
      marriage_attendance_status: g.marriage_attendance_status,
      requires_accessibility: g.accessibility?.requires_accessibility || false,
      wheelchair_users_count: g.accessibility?.wheelchair_users_count || 0,
      assistance_needed_count: g.accessibility?.assistance_needed_count || 0,
      affected_guest_names: g.accessibility?.affected_guest_names || '',
      additional_requirements: g.accessibility?.additional_requirements || '',
    });
  };

  const saveEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingGuest) return;
    try {
      await api.updateGuest(editingGuest.id, {
        ...editForm,
        attendees_count: Number(editForm.attendees_count),
        family_members_count: Number(editForm.family_members_count),
        wheelchair_users_count: Number(editForm.wheelchair_users_count),
        assistance_needed_count: Number(editForm.assistance_needed_count),
      });
      setEditingGuest(null);
      await onRefresh();
      onToast('Guest details updated successfully.');
    } catch (err: any) {
      onToast(err.message || 'Update failed', 'error');
    }
  };

  const handleWalkIn = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.addWalkInGuest({
        ...walkInForm,
        attendees_count: Number(walkInForm.attendees_count),
        family_members_count: Math.max(0, Number(walkInForm.attendees_count) - 1),
        wheelchair_users_count: walkInForm.requires_accessibility ? Number(walkInForm.wheelchair_users_count) : 0,
        attending_reception: true,
        attending_marriage: section === 'MARRIAGE',
      });
      setShowWalkIn(false);
      setWalkInForm({
        full_name: '',
        mobile_number: '',
        attendees_count: 2,
        family_group_name: '',
        food_preference: 'Vegetarian',
        requires_accessibility: false,
        wheelchair_users_count: 1,
        is_priority: false,
        auto_check_in: true,
      });
      await onRefresh();
      onToast('Walk-in / additional guest added. Run AI Allocation to seat them.');
    } catch (err: any) {
      onToast(err.message || 'Failed to add guest', 'error');
    }
  };

  const quickTogglePriority = async (g: GuestItem) => {
    try {
      await api.togglePriority(g.id, !g.is_priority, g.priority_reason || 'Organiser Selection');
      await onRefresh();
      onToast(`${g.full_name} priority set to ${!g.is_priority ? 'YES' : 'NO'}.`);
    } catch (err: any) {
      onToast(err.message, 'error');
    }
  };

  const openQrModal = async (g: GuestItem) => {
    try {
      const detail = await api.getGuestDetail(g.id, section);
      setQrGuest(detail);
    } catch (err: any) {
      onToast(err.message, 'error');
    }
  };

  const deleteGuest = async (g: GuestItem) => {
    if (!confirm(`Remove ${g.full_name} and release any assigned seats?`)) return;
    try {
      await api.deleteGuest(g.id);
      await onRefresh();
      onToast(`Removed ${g.full_name}.`);
    } catch (err: any) {
      onToast(err.message, 'error');
    }
  };

  const statusTone = (st: string) => {
    if (st === 'ARRIVED') return 'green';
    if (st === 'WALK_IN') return 'gold';
    if (st === 'CANCELLED') return 'red';
    return 'neutral';
  };

  return (
    <div className="space-y-5">
      {/* Header Controls */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h2 className="font-display text-3xl font-semibold text-[#3A3127]">
            {section === 'MARRIAGE' ? 'Marriage Guest Attendance' : 'Guest Registrations & Directory'}
          </h2>
          <p className="text-xs text-[#6B5D4D]">
            Showing {filtered.length} guest parties ({filtered.reduce((s, g) => s + g.attendees_count, 0)} total attendees)
          </p>
        </div>
        <button
          onClick={() => setShowWalkIn(true)}
          className="champagne-btn inline-flex items-center justify-center gap-2 rounded-full px-5 py-2.5 text-xs font-semibold"
        >
          <UserPlus className="h-4 w-4" />
          Add Walk-In / Guest
        </button>
      </div>

      {/* Search & Filters */}
      <div className="luxury-card grid gap-3 p-4 md:grid-cols-12">
        <div className="relative md:col-span-4">
          <Search className="absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[#9A8A77]" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search name, Guest ID, phone, family..."
            className="ivory-input w-full py-2.5 pl-10 pr-4 text-xs"
          />
        </div>
        <select value={attFilter} onChange={(e) => setAttFilter(e.target.value)} className="ivory-input px-3 py-2.5 text-xs md:col-span-2">
          <option value="ALL">All Statuses</option>
          <option value="ARRIVED">Arrived</option>
          <option value="EXPECTED">Expected</option>
          <option value="WALK_IN">Walk-In</option>
          <option value="CANCELLED">Cancelled</option>
        </select>
        <select value={prioFilter} onChange={(e) => setPrioFilter(e.target.value)} className="ivory-input px-3 py-2.5 text-xs md:col-span-2">
          <option value="ALL">All Priority</option>
          <option value="YES">Priority: Yes</option>
          <option value="NO">Priority: No</option>
        </select>
        <select value={wcFilter} onChange={(e) => setWcFilter(e.target.value)} className="ivory-input px-3 py-2.5 text-xs md:col-span-2">
          <option value="ALL">All Accessibility</option>
          <option value="YES">Wheelchair: Yes</option>
          <option value="NO">Wheelchair: No</option>
        </select>
        <select value={sortBy} onChange={(e) => setSortBy(e.target.value as any)} className="ivory-input px-3 py-2.5 text-xs md:col-span-2">
          <option value="name">Sort: Name</option>
          <option value="attendees">Sort: Party Size</option>
          <option value="priority">Sort: Priority</option>
          <option value="wheelchair">Sort: Wheelchair</option>
        </select>
      </div>

      {/* Required Guest Management Table */}
      <div className="luxury-card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[820px] text-left text-xs">
            <thead className="border-b border-[#EFE9DD] bg-[#FBF9F5] text-[11px] font-bold uppercase tracking-wider text-[#8A7B69]">
              <tr>
                <th className="px-4 py-3.5">Guest Name</th>
                <th className="px-4 py-3.5">Guest ID</th>
                <th className="px-4 py-3.5">Phone</th>
                <th className="px-4 py-3.5">Attendance</th>
                <th className="px-4 py-3.5">Wheelchair</th>
                <th className="px-4 py-3.5">Priority</th>
                <th className="px-4 py-3.5">Table</th>
                <th className="px-4 py-3.5 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#F2ECE2]">
              {filtered.map((g) => {
                const status = section === 'MARRIAGE' ? g.marriage_attendance_status : g.attendance_status;
                const wcCount = g.accessibility?.wheelchair_users_count || 0;
                return (
                  <tr key={g.id} className="transition hover:bg-[#FAF7F2]/80">
                    <td className="px-4 py-3.5">
                      <div className="font-semibold text-[#3A3127]">{g.full_name}</div>
                      <div className="text-[11px] text-[#7A6B5A]">
                        Party of {g.attendees_count}
                        {g.family_group_name ? ` · ${g.family_group_name}` : ''}
                      </div>
                    </td>
                    <td className="px-4 py-3.5 font-mono text-[11px] text-[#5C4E3F]">
                      <div>{g.invitation_id}</div>
                      <div className="text-[10px] text-[#9A8A77]">{g.registration_id}</div>
                    </td>
                    <td className="px-4 py-3.5 text-[#5C4E3F]">{g.mobile_number}</td>
                    <td className="px-4 py-3.5">
                      <StatusBadge label={status} tone={statusTone(status)} />
                    </td>
                    <td className="px-4 py-3.5">
                      {g.accessibility?.requires_accessibility ? (
                        <StatusBadge label={`Yes (${wcCount})`} tone="blue" />
                      ) : (
                        <span className="text-[#9A8A77]">No</span>
                      )}
                    </td>
                    <td className="px-4 py-3.5">
                      <button
                        onClick={() => quickTogglePriority(g)}
                        title="Toggle priority seating"
                        className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold transition ${
                          g.is_priority
                            ? 'border-[#C5A059] bg-[#FBF3E0] text-[#8E6B24]'
                            : 'border-[#E2D8C7] bg-white text-[#8A7B69] hover:border-[#C5A059]'
                        }`}
                      >
                        <Crown className="h-3 w-3" />
                        {g.is_priority ? 'Yes' : 'No'}
                      </button>
                    </td>
                    <td className="px-4 py-3.5">
                      {g.assigned_tables?.length > 0 ? (
                        <div className="flex flex-wrap gap-1">
                          {g.assigned_tables.map((t) => (
                            <span
                              key={t.table_code}
                              className="rounded-md bg-[#F4EFE6] px-2 py-0.5 font-mono text-[11px] font-semibold text-[#3A3127]"
                            >
                              {t.table_code} ({t.seats.length})
                            </span>
                          ))}
                        </div>
                      ) : (
                        <span className="italic text-[#B84A4A]">Unassigned</span>
                      )}
                    </td>
                    <td className="px-4 py-3.5 text-right">
                      <div className="inline-flex items-center gap-1">
                        <button onClick={() => openQrModal(g)} className="rounded-lg p-1.5 text-[#6B5D4D] hover:bg-[#FBF3E0] hover:text-[#A47E3A]" title="View QR Pass">
                          <QrCode className="h-4 w-4" />
                        </button>
                        <button onClick={() => openEdit(g)} className="rounded-lg p-1.5 text-[#6B5D4D] hover:bg-[#EFE9DD] hover:text-[#3A3127]" title="Edit Guest">
                          <Edit3 className="h-4 w-4" />
                        </button>
                        <button onClick={() => deleteGuest(g)} className="rounded-lg p-1.5 text-[#9E3535] hover:bg-[#FCEBEB]" title="Remove Guest">
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              })}
              {filtered.length === 0 && (
                <tr>
                  <td colSpan={8} className="px-4 py-10 text-center text-sm text-[#8A7B69]">
                    No guests match your search or filter criteria.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Edit Guest Modal */}
      <LuxuryModal open={Boolean(editingGuest)} onClose={() => setEditingGuest(null)} title="Edit Guest Details" subtitle={editingGuest?.registration_id}>
        <form onSubmit={saveEdit} className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold text-[#6B5D4D]">Full Name</label>
              <input value={editForm.full_name || ''} onChange={(e) => setEditForm({ ...editForm, full_name: e.target.value })} className="ivory-input w-full px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-[#6B5D4D]">Mobile Number</label>
              <input value={editForm.mobile_number || ''} onChange={(e) => setEditForm({ ...editForm, mobile_number: e.target.value })} className="ivory-input w-full px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-[#6B5D4D]">Attendees Count</label>
              <input type="number" min={1} max={30} value={editForm.attendees_count || 1} onChange={(e) => setEditForm({ ...editForm, attendees_count: e.target.value })} className="ivory-input w-full px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-[#6B5D4D]">Family Group Name</label>
              <input value={editForm.family_group_name || ''} onChange={(e) => setEditForm({ ...editForm, family_group_name: e.target.value })} className="ivory-input w-full px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-[#6B5D4D]">Reception Attendance</label>
              <select value={editForm.attendance_status || 'EXPECTED'} onChange={(e) => setEditForm({ ...editForm, attendance_status: e.target.value })} className="ivory-input w-full px-3 py-2 text-sm">
                <option value="EXPECTED">EXPECTED</option>
                <option value="ARRIVED">ARRIVED</option>
                <option value="WALK_IN">WALK_IN</option>
                <option value="CANCELLED">CANCELLED</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-[#6B5D4D]">Food Preference</label>
              <select value={editForm.food_preference || 'Vegetarian'} onChange={(e) => setEditForm({ ...editForm, food_preference: e.target.value })} className="ivory-input w-full px-3 py-2 text-sm">
                <option>Vegetarian</option>
                <option>Non-Vegetarian</option>
                <option>Jain Vegetarian</option>
                <option>Vegan</option>
                <option>No Preference</option>
              </select>
            </div>
          </div>

          <div className="rounded-2xl border border-[#C5A059]/30 bg-[#FBF3E0]/55 p-4">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-[#3A3127]">
                Should this guest receive priority seating?
              </span>
              <div className="flex gap-2">
                <button type="button" onClick={() => setEditForm({ ...editForm, is_priority: true })} className={`rounded-full px-3.5 py-1 text-xs font-semibold ${editForm.is_priority ? 'bg-[#C5A059] text-white' : 'bg-white text-[#6B5D4D] border border-[#E2D8C7]'}`}>Yes</button>
                <button type="button" onClick={() => setEditForm({ ...editForm, is_priority: false })} className={`rounded-full px-3.5 py-1 text-xs font-semibold ${!editForm.is_priority ? 'bg-[#3A3127] text-white' : 'bg-white text-[#6B5D4D] border border-[#E2D8C7]'}`}>No</button>
              </div>
            </div>
          </div>

          <div className="rounded-2xl border border-[#4D7EA8]/30 bg-[#EBF2F8]/55 p-4 space-y-2">
            <label className="flex items-center gap-2 text-xs font-semibold text-[#23435E]">
              <input type="checkbox" checked={Boolean(editForm.requires_accessibility)} onChange={(e) => setEditForm({ ...editForm, requires_accessibility: e.target.checked })} className="accent-[#4D7EA8]" />
              <Accessibility className="h-4 w-4" /> Requires Wheelchair / Accessibility Assistance
            </label>
            {editForm.requires_accessibility && (
              <div className="grid gap-2 pt-2 sm:grid-cols-2">
                <input type="number" min={0} placeholder="Wheelchair users" value={editForm.wheelchair_users_count || 0} onChange={(e) => setEditForm({ ...editForm, wheelchair_users_count: e.target.value })} className="ivory-input px-3 py-2 text-xs" />
                <input placeholder="Affected guest names" value={editForm.affected_guest_names || ''} onChange={(e) => setEditForm({ ...editForm, affected_guest_names: e.target.value })} className="ivory-input px-3 py-2 text-xs" />
              </div>
            )}
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setEditingGuest(null)} className="rounded-full border border-[#E2D8C7] px-5 py-2 text-xs font-semibold text-[#6B5D4D]">Cancel</button>
            <button type="submit" className="champagne-btn rounded-full px-6 py-2 text-xs font-semibold">Save Changes</button>
          </div>
        </form>
      </LuxuryModal>

      {/* Walk-In Guest Modal */}
      <LuxuryModal open={showWalkIn} onClose={() => setShowWalkIn(false)} title="Add Walk-In or Additional Guest" subtitle="Overflow & surprise arrivals are immediately flagged for seating">
        <form onSubmit={handleWalkIn} className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <input required placeholder="Full Name *" value={walkInForm.full_name} onChange={(e) => setWalkInForm({ ...walkInForm, full_name: e.target.value })} className="ivory-input px-3.5 py-2.5 text-sm" />
            <input required placeholder="Mobile Number *" value={walkInForm.mobile_number} onChange={(e) => setWalkInForm({ ...walkInForm, mobile_number: e.target.value })} className="ivory-input px-3.5 py-2.5 text-sm" />
            <input required type="number" min={1} max={20} placeholder="Total People" value={walkInForm.attendees_count} onChange={(e) => setWalkInForm({ ...walkInForm, attendees_count: Number(e.target.value) })} className="ivory-input px-3.5 py-2.5 text-sm" />
            <input placeholder="Family / Group Name" value={walkInForm.family_group_name} onChange={(e) => setWalkInForm({ ...walkInForm, family_group_name: e.target.value })} className="ivory-input px-3.5 py-2.5 text-sm" />
          </div>
          <div className="flex flex-wrap gap-4 text-xs font-medium text-[#3A3127]">
            <label className="flex items-center gap-2"><input type="checkbox" checked={walkInForm.is_priority} onChange={(e) => setWalkInForm({ ...walkInForm, is_priority: e.target.checked })} className="accent-[#C5A059]" /> Priority Seating</label>
            <label className="flex items-center gap-2"><input type="checkbox" checked={walkInForm.requires_accessibility} onChange={(e) => setWalkInForm({ ...walkInForm, requires_accessibility: e.target.checked })} className="accent-[#4D7EA8]" /> Wheelchair Needed</label>
            <label className="flex items-center gap-2"><input type="checkbox" checked={walkInForm.auto_check_in} onChange={(e) => setWalkInForm({ ...walkInForm, auto_check_in: e.target.checked })} className="accent-[#5A8F69]" /> Mark Arrived Now</label>
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setShowWalkIn(false)} className="rounded-full border border-[#E2D8C7] px-5 py-2 text-xs font-semibold text-[#6B5D4D]">Cancel</button>
            <button type="submit" className="champagne-btn inline-flex items-center gap-1.5 rounded-full px-6 py-2 text-xs font-semibold">
              <Plus className="h-3.5 w-3.5" /> Add Guest
            </button>
          </div>
        </form>
      </LuxuryModal>

      {/* QR Preview Modal */}
      <LuxuryModal open={Boolean(qrGuest)} onClose={() => setQrGuest(null)} title={qrGuest?.full_name || 'Guest QR'} subtitle={qrGuest?.registration_id} maxWidth="max-w-sm">
        {qrGuest && (
          <div className="text-center">
            {qrGuest.qr_data_url && (
              <img src={qrGuest.qr_data_url} alt="Guest QR" className="mx-auto h-52 w-52 rounded-2xl border border-[#C5A059]/30 bg-white p-3" />
            )}
            <p className="mt-3 text-xs text-[#6B5D4D]">Invitation: <strong>{qrGuest.invitation_id}</strong></p>
            <p className="mt-1 text-xs text-[#6B5D4D]">Party of <strong>{qrGuest.attendees_count}</strong></p>
          </div>
        )}
      </LuxuryModal>
    </div>
  );
}
