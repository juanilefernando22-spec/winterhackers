import React, { useState } from 'react';
import { Accessibility, ArrowLeft, CheckCircle2, Download, QrCode, Search, Sparkles } from 'lucide-react';
import { api } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { FloralDivider } from '../components/ui/MotionPrimitives';
import type { WeddingPublic } from '../types';

interface GuestAuthPageProps {
  onBack: () => void;
  onEnterPortal: () => void;
}

export function GuestAuthPage({ onBack, onEnterPortal }: GuestAuthPageProps) {
  const { loginGuestSession } = useAuth();
  const [mode, setMode] = useState<'register' | 'login'>('register');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [lookupWedding, setLookupWedding] = useState<WeddingPublic | null>(null);
  const [regSuccess, setRegSuccess] = useState<any>(null);

  // Registration form
  const [form, setForm] = useState({
    organiser_code: 'WED-2026-A82K9',
    full_name: '',
    invitation_id: '',
    mobile_number: '',
    email: '',
    attendees_count: 2,
    family_members_count: 1,
    family_group_name: '',
    attending_reception: true,
    attending_marriage: true,
    requires_accessibility: false,
    wheelchair_users_count: 1,
    assistance_needed_count: 1,
    affected_guest_names: '',
    additional_requirements: '',
    food_preference: 'Vegetarian',
    seating_preference: '',
  });

  // Login form
  const [loginForm, setLoginForm] = useState({
    organiser_code: 'WED-2026-A82K9',
    invitation_id: 'INV-101',
    mobile_number: '9876543210',
  });

  const setField = (k: string, v: any) => setForm((p) => ({ ...p, [k]: v }));

  const handleVerifyCode = async () => {
    setError('');
    setLookupWedding(null);
    try {
      const w = await api.lookupWedding(form.organiser_code.trim());
      setLookupWedding(w);
    } catch (err: any) {
      setError(err.message || 'Wedding code not found');
    }
  };

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const res = await api.guestRegister({
        ...form,
        organiser_code: form.organiser_code.trim().toUpperCase(),
        invitation_id: form.invitation_id.trim().toUpperCase(),
        attendees_count: Number(form.attendees_count),
        family_members_count: Number(form.family_members_count),
        wheelchair_users_count: form.requires_accessibility ? Number(form.wheelchair_users_count) : 0,
        assistance_needed_count: form.requires_accessibility ? Number(form.assistance_needed_count) : 0,
      });
      loginGuestSession(res.access_token);
      setRegSuccess(res);
    } catch (err: any) {
      setError(err.message || 'Could not complete registration');
    } finally {
      setLoading(false);
    }
  };

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const res = await api.guestLogin({
        organiser_code: loginForm.organiser_code.trim().toUpperCase(),
        invitation_id: loginForm.invitation_id.trim().toUpperCase() || undefined,
        mobile_number: loginForm.mobile_number.trim(),
      });
      loginGuestSession(res.access_token);
      onEnterPortal();
    } catch (err: any) {
      setError(err.message || 'Guest login failed');
    } finally {
      setLoading(false);
    }
  };

  const downloadQR = () => {
    if (!regSuccess?.guest?.qr_data_url) return;
    const link = document.createElement('a');
    link.href = regSuccess.guest.qr_data_url;
    link.download = `WedWise-QR-${regSuccess.guest.registration_id}.png`;
    link.click();
  };

  if (regSuccess) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#FAF7F2] px-4 py-12">
        <div className="luxury-card w-full max-w-xl p-8 text-center md:p-10">
          <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-full bg-[#EAF5ED] text-[#356945]">
            <CheckCircle2 className="h-9 w-9" />
          </div>
          <h2 className="mt-4 font-display text-4xl font-semibold text-[#3A3127]">
            Registration Confirmed
          </h2>
          <p className="mt-2 text-sm text-[#6B5D4D]">{regSuccess.message}</p>

          <div className="mx-auto mt-6 inline-block rounded-3xl border-2 border-[#C5A059]/35 bg-white p-5 shadow-md">
            <img
              src={regSuccess.guest.qr_data_url}
              alt="Guest Entrance QR Pass"
              className="mx-auto h-52 w-52 rounded-xl"
            />
            <div className="mt-3 font-mono text-sm font-bold text-[#3A3127]">
              {regSuccess.guest.registration_id}
            </div>
            <div className="text-xs text-[#6B5D4D]">
              {regSuccess.guest.full_name} · {regSuccess.guest.attendees_count} attendee(s)
            </div>
          </div>

          <div className="mt-6 rounded-2xl border border-[#C5A059]/25 bg-[#FBF3E0]/80 p-4 text-xs text-[#6B5D4D]">
            <strong>Entrance Notice:</strong> Present this QR code at the wedding reception desk so
            our staff can instantly check you in and guide your party directly to your assigned table.
          </div>

          <div className="mt-6 flex flex-col gap-3 sm:flex-row">
            <button
              onClick={downloadQR}
              className="champagne-btn flex flex-1 items-center justify-center gap-2 rounded-full py-3 text-sm font-semibold"
            >
              <Download className="h-4 w-4" />
              Download QR Code
            </button>
            <button
              onClick={onEnterPortal}
              className="flex flex-1 items-center justify-center gap-2 rounded-full border border-[#C5A059]/45 bg-white py-3 text-sm font-semibold text-[#3A3127] hover:bg-[#EFE9DD]"
            >
              Open Guest Portal
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[#FAF7F2]">
      <div className="mx-auto max-w-3xl px-4 py-8 md:px-8">
        <button
          onClick={onBack}
          className="mb-6 inline-flex items-center gap-2 rounded-full border border-[#E2D8C7] bg-white px-4 py-2 text-xs font-semibold text-[#5C4E3F] transition hover:bg-[#EFE9DD]"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to Home
        </button>

        <div className="mb-6 text-center">
          <div className="mx-auto mb-3 inline-flex h-12 w-12 items-center justify-center rounded-2xl bg-[#F9ECEE] text-[#9D5962]">
            <QrCode className="h-6 w-6" />
          </div>
          <h1 className="font-display text-4xl font-semibold text-[#3A3127] sm:text-5xl">
            Guest <span className="italic text-[#9D5962]">Portal</span>
          </h1>
          <p className="mt-2 text-sm text-[#6B5D4D]">
            Register your attendance, request accessibility seating, or access your personal QR pass
          </p>
          <FloralDivider className="mt-4" />
        </div>

        <div className="mx-auto mb-8 flex max-w-sm rounded-full border border-[#E2D8C7] bg-white p-1 shadow-2xs">
          <button
            onClick={() => {
              setMode('register');
              setError('');
            }}
            className={`flex-1 rounded-full py-2 text-xs font-semibold transition ${
              mode === 'register' ? 'bg-[#3A3127] text-white' : 'text-[#6B5D4D] hover:text-[#3A3127]'
            }`}
          >
            New Guest Registration
          </button>
          <button
            onClick={() => {
              setMode('login');
              setError('');
            }}
            className={`flex-1 rounded-full py-2 text-xs font-semibold transition ${
              mode === 'login' ? 'bg-[#3A3127] text-white' : 'text-[#6B5D4D] hover:text-[#3A3127]'
            }`}
          >
            Guest Login
          </button>
        </div>

        {error && (
          <div className="mb-5 rounded-2xl border border-[#EBC0C0] bg-[#FCEBEB] px-4 py-3 text-sm text-[#9E3535]">
            {error}
          </div>
        )}

        {mode === 'login' ? (
          <form onSubmit={handleLogin} className="luxury-card mx-auto max-w-lg space-y-5 p-8">
            <div>
              <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-[#6B5D4D]">
                Organiser's Unique Wedding Code *
              </label>
              <input
                required
                value={loginForm.organiser_code}
                onChange={(e) => setLoginForm((p) => ({ ...p, organiser_code: e.target.value.toUpperCase() }))}
                className="ivory-input w-full px-4 py-3 font-mono text-sm uppercase"
                placeholder="WED-2026-A82K9"
              />
            </div>
            <div>
              <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-[#6B5D4D]">
                Invitation / Guest ID
              </label>
              <input
                value={loginForm.invitation_id}
                onChange={(e) => setLoginForm((p) => ({ ...p, invitation_id: e.target.value.toUpperCase() }))}
                className="ivory-input w-full px-4 py-3 text-sm uppercase"
                placeholder="INV-101"
              />
            </div>
            <div>
              <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-[#6B5D4D]">
                Registered Mobile Number *
              </label>
              <input
                required
                value={loginForm.mobile_number}
                onChange={(e) => setLoginForm((p) => ({ ...p, mobile_number: e.target.value }))}
                className="ivory-input w-full px-4 py-3 text-sm"
                placeholder="9876543210"
              />
            </div>
            <button
              type="submit"
              disabled={loading}
              className="w-full rounded-full bg-[#3A3127] py-3.5 text-sm font-semibold text-white transition hover:bg-[#2A231B]"
            >
              {loading ? 'Verifying...' : 'View My QR Pass & Table'}
            </button>
            <div className="rounded-xl border border-[#EFE9DD] bg-[#FBF9F5] p-3 text-center text-xs text-[#6B5D4D]">
              Demo Guest pre-filled: <strong>WED-2026-A82K9</strong> · <strong>INV-101</strong> · <strong>9876543210</strong>
            </div>
          </form>
        ) : (
          <form onSubmit={handleRegister} className="luxury-card space-y-6 p-6 md:p-8">
            {/* Wedding Code Verification */}
            <div className="rounded-2xl border border-[#C5A059]/30 bg-[#FBF9F5] p-4">
              <label className="mb-1.5 block text-xs font-bold uppercase tracking-wider text-[#9D7B3B]">
                Organiser's Unique Wedding Code *
              </label>
              <div className="flex gap-2">
                <input
                  required
                  value={form.organiser_code}
                  onChange={(e) => setField('organiser_code', e.target.value.toUpperCase())}
                  className="ivory-input flex-1 px-4 py-2.5 font-mono text-sm uppercase"
                  placeholder="WED-2026-A82K9"
                />
                <button
                  type="button"
                  onClick={handleVerifyCode}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-[#C5A059]/45 bg-white px-4 text-xs font-semibold text-[#3A3127] hover:bg-[#FBF3E0]"
                >
                  <Search className="h-3.5 w-3.5" /> Verify
                </button>
              </div>
              {lookupWedding && (
                <div className="mt-2.5 flex items-center gap-2 text-xs text-[#356945]">
                  <Sparkles className="h-3.5 w-3.5" />
                  Verified: <strong>{lookupWedding.wedding_name}</strong> ({lookupWedding.reception_venue})
                </div>
              )}
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-semibold text-[#6B5D4D]">Guest Full Name *</label>
                <input required value={form.full_name} onChange={(e) => setField('full_name', e.target.value)} className="ivory-input w-full px-3.5 py-2.5 text-sm" placeholder="e.g. Aarushi & Karan Mehta" />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-[#6B5D4D]">Guest ID / Invitation ID *</label>
                <input required value={form.invitation_id} onChange={(e) => setField('invitation_id', e.target.value.toUpperCase())} className="ivory-input w-full px-3.5 py-2.5 text-sm uppercase" placeholder="e.g. INV-204" />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-[#6B5D4D]">Mobile Number *</label>
                <input required value={form.mobile_number} onChange={(e) => setField('mobile_number', e.target.value)} className="ivory-input w-full px-3.5 py-2.5 text-sm" placeholder="e.g. 9811122233" />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-[#6B5D4D]">Family / Group Name (Optional)</label>
                <input value={form.family_group_name} onChange={(e) => setField('family_group_name', e.target.value)} className="ivory-input w-full px-3.5 py-2.5 text-sm" placeholder="e.g. Kapoor Family" />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-[#6B5D4D]">Total People Attending (incl. you) *</label>
                <input required type="number" min={1} max={30} value={form.attendees_count} onChange={(e) => setField('attendees_count', e.target.value)} className="ivory-input w-full px-3.5 py-2.5 text-sm" />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-[#6B5D4D]">Accompanying Family Members</label>
                <input type="number" min={0} max={29} value={form.family_members_count} onChange={(e) => setField('family_members_count', e.target.value)} className="ivory-input w-full px-3.5 py-2.5 text-sm" />
              </div>
            </div>

            {/* Attending Events */}
            <div className="flex flex-wrap gap-6 rounded-2xl border border-[#EFE9DD] bg-[#FBF9F5] px-4 py-3 text-sm">
              <label className="flex cursor-pointer items-center gap-2">
                <input type="checkbox" checked={form.attending_reception} onChange={(e) => setField('attending_reception', e.target.checked)} className="h-4 w-4 accent-[#C5A059]" />
                Attending Reception
              </label>
              <label className="flex cursor-pointer items-center gap-2">
                <input type="checkbox" checked={form.attending_marriage} onChange={(e) => setField('attending_marriage', e.target.checked)} className="h-4 w-4 accent-[#C5A059]" />
                Attending Marriage Ceremony
              </label>
            </div>

            {/* REQUIRED Wheelchair / Accessibility Question */}
            <div className="rounded-2xl border border-[#4D7EA8]/35 bg-[#EBF2F8]/55 p-5">
              <div className="flex items-start gap-3">
                <Accessibility className="mt-0.5 h-5 w-5 shrink-0 text-[#2F6189]" />
                <div className="flex-1">
                  <div className="text-sm font-semibold text-[#23435E]">
                    Will any physically challenged or wheelchair-dependent persons be attending?
                  </div>
                  <div className="mt-3 flex gap-3">
                    <button
                      type="button"
                      onClick={() => setField('requires_accessibility', true)}
                      className={`rounded-full border px-5 py-1.5 text-xs font-semibold transition ${
                        form.requires_accessibility
                          ? 'border-[#2F6189] bg-[#2F6189] text-white'
                          : 'border-[#BDD3E5] bg-white text-[#2F6189]'
                      }`}
                    >
                      Yes
                    </button>
                    <button
                      type="button"
                      onClick={() => setField('requires_accessibility', false)}
                      className={`rounded-full border px-5 py-1.5 text-xs font-semibold transition ${
                        !form.requires_accessibility
                          ? 'border-[#3A3127] bg-[#3A3127] text-white'
                          : 'border-[#BDD3E5] bg-white text-[#2F6189]'
                      }`}
                    >
                      No
                    </button>
                  </div>

                  {form.requires_accessibility && (
                    <div className="mt-4 grid gap-3 border-t border-[#BDD3E5] pt-4 sm:grid-cols-2">
                      <div>
                        <label className="mb-1 block text-xs font-semibold text-[#23435E]">Number of wheelchair users</label>
                        <input type="number" min={0} max={10} value={form.wheelchair_users_count} onChange={(e) => setField('wheelchair_users_count', e.target.value)} className="ivory-input w-full px-3 py-2 text-sm" />
                      </div>
                      <div>
                        <label className="mb-1 block text-xs font-semibold text-[#23435E]">People needing accessibility assistance</label>
                        <input type="number" min={0} max={10} value={form.assistance_needed_count} onChange={(e) => setField('assistance_needed_count', e.target.value)} className="ivory-input w-full px-3 py-2 text-sm" />
                      </div>
                      <div className="sm:col-span-2">
                        <label className="mb-1 block text-xs font-semibold text-[#23435E]">Names of those guests</label>
                        <input value={form.affected_guest_names} onChange={(e) => setField('affected_guest_names', e.target.value)} className="ivory-input w-full px-3 py-2 text-sm" placeholder="Comma-separated names" />
                      </div>
                      <div className="sm:col-span-2">
                        <label className="mb-1 block text-xs font-semibold text-[#23435E]">Any additional accessibility requirements</label>
                        <textarea rows={2} value={form.additional_requirements} onChange={(e) => setField('additional_requirements', e.target.value)} className="ivory-input w-full px-3 py-2 text-sm" placeholder="e.g. Wide aisle, near entrance ramp, quieter acoustic area..." />
                      </div>
                    </div>
                  )}
                </div>
              </div>
            </div>

            {/* Food & Seating Preferences */}
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-semibold text-[#6B5D4D]">Food Preference (Optional)</label>
                <select value={form.food_preference} onChange={(e) => setField('food_preference', e.target.value)} className="ivory-input w-full px-3.5 py-2.5 text-sm">
                  <option>Vegetarian</option>
                  <option>Non-Vegetarian</option>
                  <option>Jain Vegetarian</option>
                  <option>Vegan</option>
                  <option>Gluten-Free</option>
                  <option>No Preference</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-[#6B5D4D]">Family / Group Seating Preference</label>
                <input value={form.seating_preference} onChange={(e) => setField('seating_preference', e.target.value)} className="ivory-input w-full px-3.5 py-2.5 text-sm" placeholder="e.g. Near Kapoor Family" />
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="champagne-btn w-full rounded-full py-3.5 text-sm font-semibold"
            >
              {loading ? 'Registering & Generating QR...' : 'Complete Registration & Get QR Pass'}
            </button>
          </form>
        )}
      </div>
    </div>
  );
}
