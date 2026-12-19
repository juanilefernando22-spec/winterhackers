import React, { useEffect, useState } from 'react';
import { ExternalLink, Eye, Gift, Plus, Trash2, Upload } from 'lucide-react';
import { api } from '../../api/client';
import type { GiftItem } from '../../types';
import { LuxuryModal, StatusBadge } from '../../components/ui/MotionPrimitives';

export function GiftIdeasPage({
  onToast,
}: {
  onToast: (msg: string, tone?: 'success' | 'error') => void;
}) {
  const [items, setItems] = useState<GiftItem[]>([]);
  const [introNote, setIntroNote] = useState('');
  const [guestPreview, setGuestPreview] = useState(false);
  const [showAdd, setShowAdd] = useState(false);
  const [form, setForm] = useState({
    name: '',
    category: 'Home Appliances',
    description: '',
    estimated_price: '',
    external_link: '',
  });
  const [file, setFile] = useState<File | null>(null);

  const load = async () => {
    try {
      const res = await api.listGifts();
      setItems(res.items);
      setIntroNote(res.gift_intro_note || '');
    } catch {}
  };

  useEffect(() => {
    load();
  }, []);

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const fd = new FormData();
      fd.append('name', form.name);
      fd.append('category', form.category);
      fd.append('description', form.description);
      fd.append('estimated_price', form.estimated_price);
      fd.append('external_link', form.external_link);
      if (file) fd.append('image', file);
      await api.createGift(fd);
      setShowAdd(false);
      setForm({ name: '', category: 'Home Appliances', description: '', estimated_price: '', external_link: '' });
      setFile(null);
      await load();
      onToast('Gift suggestion added.');
    } catch (err: any) {
      onToast(err.message, 'error');
    }
  };

  const handleDelete = async (id: number) => {
    if (!confirm('Remove this gift suggestion?')) return;
    await api.deleteGift(id);
    await load();
    onToast('Gift removed.');
  };

  return (
    <div className="space-y-6">
      {/* Editorial Showcase Banner */}
      <div className="luxury-card overflow-hidden">
        <div className="grid items-center md:grid-cols-12">
          <div className="h-48 md:col-span-5 md:h-full">
            <img src="/images/gift-showcase.jpg" alt="Curated wedding gifts" className="h-full w-full object-cover" />
          </div>
          <div className="p-6 md:col-span-7 md:p-8">
            <StatusBadge label="Optional Suggestions — Never Mandatory" tone="gold" />
            <h2 className="mt-2 font-display text-4xl font-semibold text-[#3A3127]">
              Gift Ideas &amp; Preferences
            </h2>
            <p className="mt-2 text-sm leading-relaxed text-[#6B5D4D]">{introNote}</p>
            <div className="mt-5 flex flex-wrap gap-3">
              {!guestPreview && (
                <button
                  onClick={() => setShowAdd(true)}
                  className="champagne-btn inline-flex items-center gap-2 rounded-full px-5 py-2.5 text-xs font-semibold"
                >
                  <Plus className="h-4 w-4" /> Add Gift Suggestion
                </button>
              )}
              <button
                onClick={() => setGuestPreview((p) => !p)}
                className="inline-flex items-center gap-2 rounded-full border border-[#C5A059]/45 bg-white px-5 py-2.5 text-xs font-semibold text-[#3A3127] hover:bg-[#FBF3E0]"
              >
                <Eye className="h-4 w-4 text-[#A47E3A]" />
                {guestPreview ? 'Exit Guest Read-Only View' : 'Preview Guest Read-Only View'}
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Gift Cards Grid */}
      <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
        {items.map((g) => (
          <div key={g.id} className="luxury-card luxury-card-hover flex flex-col overflow-hidden p-5">
            {g.image_url ? (
              <img src={g.image_url} alt={g.name} className="mb-4 h-40 w-full rounded-2xl object-cover" />
            ) : (
              <div className="mb-4 flex h-32 items-center justify-center rounded-2xl bg-gradient-to-br from-[#FBF3E0] to-[#F9ECEE]">
                <Gift className="h-9 w-9 text-[#C5A059]" />
              </div>
            )}
            <div className="flex items-start justify-between gap-2">
              <StatusBadge label={g.category} tone="neutral" />
              {!guestPreview && (
                <button onClick={() => handleDelete(g.id)} className="rounded-lg p-1 text-[#9E3535] hover:bg-[#FCEBEB]" title="Delete">
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              )}
            </div>
            <h3 className="mt-2.5 font-display text-2xl font-semibold text-[#3A3127]">{g.name}</h3>
            {g.estimated_price && (
              <div className="mt-0.5 text-xs font-semibold text-[#A47E3A]">{g.estimated_price}</div>
            )}
            <p className="mt-2 flex-1 text-xs leading-relaxed text-[#6B5D4D]">{g.description}</p>
            {g.external_link && (
              <a
                href={g.external_link}
                target="_blank"
                rel="noreferrer"
                className="mt-4 inline-flex items-center gap-1 text-xs font-semibold text-[#9D7B3B] hover:underline"
              >
                Optional Product Link <ExternalLink className="h-3 w-3" />
              </a>
            )}
          </div>
        ))}
      </div>

      <LuxuryModal open={showAdd} onClose={() => setShowAdd(false)} title="Add Preferred Gift Idea" subtitle="Guests will see this as an optional suggestion only">
        <form onSubmit={handleAdd} className="space-y-4">
          <input required placeholder="Gift Name *" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="ivory-input w-full px-3.5 py-2.5 text-sm" />
          <div className="grid gap-3 sm:grid-cols-2">
            <select value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} className="ivory-input px-3.5 py-2.5 text-sm">
              <option>Home Appliances</option>
              <option>Kitchen Equipment</option>
              <option>Furniture</option>
              <option>Gift Vouchers</option>
              <option>Home Decoration</option>
              <option>Other Custom Gifts</option>
            </select>
            <input placeholder="Estimated Price (Optional)" value={form.estimated_price} onChange={(e) => setForm({ ...form, estimated_price: e.target.value })} className="ivory-input px-3.5 py-2.5 text-sm" />
          </div>
          <textarea rows={3} placeholder="Description" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} className="ivory-input w-full px-3.5 py-2.5 text-sm" />
          <input placeholder="Optional Link (https://...)" value={form.external_link} onChange={(e) => setForm({ ...form, external_link: e.target.value })} className="ivory-input w-full px-3.5 py-2.5 text-sm" />
          <label className="flex cursor-pointer items-center justify-center gap-2 rounded-2xl border border-dashed border-[#C5A059]/50 bg-[#FBF9F5] p-4 text-xs font-semibold text-[#6B5D4D] hover:bg-[#FBF3E0]">
            <Upload className="h-4 w-4 text-[#A47E3A]" />
            {file ? `Selected: ${file.name}` : 'Upload Gift Image (PNG/JPG/WEBP)'}
            <input type="file" accept="image/*" onChange={(e) => setFile(e.target.files?.[0] || null)} className="hidden" />
          </label>
          <button type="submit" className="champagne-btn w-full rounded-full py-3 text-sm font-semibold">
            Save Gift Preference
          </button>
        </form>
      </LuxuryModal>
    </div>
  );
}
