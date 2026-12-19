import React, { useEffect, useState } from 'react';
import { CalendarHeart, MapPin, Megaphone, Plus, Save, Trash2 } from 'lucide-react';
import { api } from '../../api/client';
import { StatusBadge } from '../../components/ui/MotionPrimitives';

export function MarriageDetailsPage({
  onRefresh,
  onToast,
}: {
  onRefresh: () => Promise<void>;
  onToast: (msg: string, tone?: 'success' | 'error') => void;
}) {
  const [form, setForm] = useState<any>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api.getWeddingDetails().then(setForm).catch(() => {});
  }, []);

  if (!form) return <div className="p-6 text-sm text-[#8A7B69]">Loading marriage details...</div>;

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await api.updateWeddingDetails({
        couple_names: form.couple_names,
        wedding_date: form.wedding_date,
        wedding_time: form.wedding_time,
        marriage_venue: form.marriage_venue,
        marriage_address: form.marriage_address,
        marriage_capacity: Number(form.marriage_capacity),
        reception_date: form.reception_date,
        reception_time: form.reception_time,
        reception_venue: form.reception_venue,
        reception_address: form.reception_address,
        theme_note: form.theme_note,
      });
      await onRefresh();
      onToast('Marriage & venue configuration saved.');
    } catch (err: any) {
      onToast(err.message, 'error');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Editorial Ceremony Hero */}
      <div className="relative overflow-hidden rounded-3xl border border-[#C5A059]/25 shadow-md">
        <img src="/images/ceremony-hero.jpg" alt="Marriage Venue" className="h-52 w-full object-cover" />
        <div className="absolute inset-0 bg-gradient-to-r from-[#2E251C]/75 via-[#2E251C]/40 to-transparent" />
        <div className="absolute inset-0 flex flex-col justify-end p-6 text-white">
          <span className="text-[11px] font-bold uppercase tracking-[0.22em] text-[#DFC68F]">
            Separate Marriage Ceremony Configuration
          </span>
          <h2 className="mt-1 font-display text-4xl font-semibold">{form.couple_names}</h2>
          <p className="mt-1 flex items-center gap-1.5 text-xs text-[#F5EFE6]">
            <MapPin className="h-3.5 w-3.5 text-[#DFC68F]" /> {form.marriage_venue} · {form.wedding_date} at {form.wedding_time}
          </p>
        </div>
      </div>

      <form onSubmit={save} className="luxury-card space-y-5 p-6 md:p-8">
        <h3 className="flex items-center gap-2 font-display text-2xl font-semibold text-[#3A3127]">
          <CalendarHeart className="h-5 w-5 text-[#A47E3A]" /> Edit Marriage &amp; Reception Venue Details
        </h3>
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="mb-1 block text-xs font-semibold text-[#6B5D4D]">Couple's Names</label>
            <input value={form.couple_names || ''} onChange={(e) => setForm({ ...form, couple_names: e.target.value })} className="ivory-input w-full px-3.5 py-2.5 text-sm" />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-[#6B5D4D]">Theme / Floral Note</label>
            <input value={form.theme_note || ''} onChange={(e) => setForm({ ...form, theme_note: e.target.value })} className="ivory-input w-full px-3.5 py-2.5 text-sm" />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-[#6B5D4D]">Marriage Date</label>
            <input type="date" value={form.wedding_date || ''} onChange={(e) => setForm({ ...form, wedding_date: e.target.value })} className="ivory-input w-full px-3.5 py-2.5 text-sm" />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-[#6B5D4D]">Marriage Time</label>
            <input value={form.wedding_time || ''} onChange={(e) => setForm({ ...form, wedding_time: e.target.value })} className="ivory-input w-full px-3.5 py-2.5 text-sm" />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-[#6B5D4D]">Marriage Venue</label>
            <input value={form.marriage_venue || ''} onChange={(e) => setForm({ ...form, marriage_venue: e.target.value })} className="ivory-input w-full px-3.5 py-2.5 text-sm" />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-[#6B5D4D]">Marriage Address</label>
            <input value={form.marriage_address || ''} onChange={(e) => setForm({ ...form, marriage_address: e.target.value })} className="ivory-input w-full px-3.5 py-2.5 text-sm" />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-[#6B5D4D]">Reception Venue (Separate)</label>
            <input value={form.reception_venue || ''} onChange={(e) => setForm({ ...form, reception_venue: e.target.value })} className="ivory-input w-full px-3.5 py-2.5 text-sm" />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-[#6B5D4D]">Reception Date &amp; Time</label>
            <div className="flex gap-2">
              <input type="date" value={form.reception_date || ''} onChange={(e) => setForm({ ...form, reception_date: e.target.value })} className="ivory-input w-full px-3 py-2.5 text-xs" />
              <input value={form.reception_time || ''} onChange={(e) => setForm({ ...form, reception_time: e.target.value })} className="ivory-input w-28 px-3 py-2.5 text-xs" />
            </div>
          </div>
        </div>
        <button type="submit" disabled={saving} className="champagne-btn inline-flex items-center gap-2 rounded-full px-6 py-2.5 text-xs font-semibold">
          <Save className="h-4 w-4" /> {saving ? 'Saving...' : 'Save Event Details'}
        </button>
      </form>
    </div>
  );
}

export function MarriageAnnouncementsPage({
  onToast,
}: {
  onToast: (msg: string, tone?: 'success' | 'error') => void;
}) {
  const [items, setItems] = useState<any[]>([]);
  const [title, setTitle] = useState('');
  const [message, setMessage] = useState('');
  const [priority, setPriority] = useState('IMPORTANT');

  const load = async () => {
    setItems(await api.listAnnouncements());
  };

  useEffect(() => {
    load().catch(() => {});
  }, []);

  const add = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.createAnnouncement({ event_section: 'MARRIAGE', title, message, priority });
      setTitle('');
      setMessage('');
      await load();
      onToast('Announcement published to guests.');
    } catch (err: any) {
      onToast(err.message, 'error');
    }
  };

  const remove = async (id: number) => {
    await api.deleteAnnouncement(id);
    await load();
    onToast('Announcement removed.');
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="font-display text-3xl font-semibold text-[#3A3127]">
          Important Event Announcements
        </h2>
        <p className="text-xs text-[#6B5D4D]">
          Messages published here appear immediately in every guest's private portal.
        </p>
      </div>

      <form onSubmit={add} className="luxury-card space-y-4 p-6">
        <div className="grid gap-3 sm:grid-cols-3">
          <input required placeholder="Announcement title" value={title} onChange={(e) => setTitle(e.target.value)} className="ivory-input px-3.5 py-2.5 text-sm sm:col-span-2" />
          <select value={priority} onChange={(e) => setPriority(e.target.value)} className="ivory-input px-3.5 py-2.5 text-sm">
            <option value="IMPORTANT">Important</option>
            <option value="INFO">Info</option>
          </select>
        </div>
        <textarea required rows={3} placeholder="Write details for guests (arrival timing, valet, dress code, accessibility shuttle)..." value={message} onChange={(e) => setMessage(e.target.value)} className="ivory-input w-full px-3.5 py-2.5 text-sm" />
        <button type="submit" className="champagne-btn inline-flex items-center gap-1.5 rounded-full px-6 py-2.5 text-xs font-semibold">
          <Plus className="h-4 w-4" /> Publish Announcement
        </button>
      </form>

      <div className="space-y-3">
        {items.map((a) => (
          <div key={a.id} className="luxury-card flex items-start justify-between gap-4 p-5">
            <div>
              <div className="flex items-center gap-2">
                <Megaphone className="h-4 w-4 text-[#A47E3A]" />
                <span className="font-display text-xl font-semibold text-[#3A3127]">{a.title}</span>
                <StatusBadge label={a.priority} tone={a.priority === 'IMPORTANT' ? 'blush' : 'neutral'} />
              </div>
              <p className="mt-1.5 text-sm text-[#6B5D4D]">{a.message}</p>
            </div>
            <button onClick={() => remove(a.id)} className="rounded-lg p-2 text-[#9E3535] hover:bg-[#FCEBEB]">
              <Trash2 className="h-4 w-4" />
            </button>
          </div>
        ))}
      </div>
    </div>
  );
}
