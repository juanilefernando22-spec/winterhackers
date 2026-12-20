import React, { useState } from 'react';
import { ArrowLeft, CheckCircle2, Copy, Gift, Plus, Sparkles, Trash2 } from 'lucide-react';
import { api } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { FloralDivider } from '../components/ui/MotionPrimitives';

interface OrganiserAuthPageProps {
  initialMode?: 'login' | 'register';
  onBack: () => void;
  onSuccess: () => void;
}

export function OrganiserAuthPage({
  initialMode = 'login',
  onBack,
  onSuccess,
}: OrganiserAuthPageProps) {
  const { loginOrganiserSession } = useAuth();
  const [mode, setMode] = useState<'login' | 'register'>(initialMode);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [createdCode, setCreatedCode] = useState<string | null>(null);
  const [pendingSession, setPendingSession] = useState<any>(null);

  // Login state
  const [loginEmail, setLoginEmail] = useState('elena@wedwise.ai');
  const [loginPassword, setLoginPassword] = useState('Wedding2026!');
  const [loginCode, setLoginCode] = useState('');

  // Setup state
  const [form, setForm] = useState({
    full_name: '',
    email: '',
    phone: '',
    password: '',
    wedding_name: '',
    couple_names: '',
    wedding_date: '2026-12-20',
    wedding_time: '10:30 AM',
    reception_date: '2026-12-21',
    reception_time: '6:30 PM',
    reception_venue: '',
    reception_address: '',
    reception_capacity: 120,
    reception_tables_count: 10,
    reception_seats_per_table: 10,
    reception_wheelchair_spaces: 6,
    reception_emergency_tables: 2,
    reception_emergency_seats_per_table: 8,
    marriage_venue: '',
    marriage_address: '',
    marriage_capacity: 120,
    marriage_tables_count: 10,
    marriage_seats_per_table: 10,
    marriage_wheelchair_spaces: 6,
    marriage_emergency_tables: 2,
    marriage_emergency_seats_per_table: 8,
    gift_intro_note:
      'Your presence is the greatest gift of all. Should you wish to honour us with a token of love, these optional suggestions are close to our hearts.',
  });

  const [gifts, setGifts] = useState<Array<{ name: string; category: string; description: string }>>([
    { name: 'Espresso Coffee Maker', category: 'Home Appliances', description: 'Optional suggestion for our new kitchen' },
  ]);

  const setField = (k: string, v: any) => setForm((prev) => ({ ...prev, [k]: v }));

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const res = await api.organiserLogin({
        email: loginEmail,
        password: loginPassword,
        organiser_code: loginCode.trim() || undefined,
      });
      loginOrganiserSession(res.access_token, res.organiser, res.wedding);
      onSuccess();
    } catch (err: any) {
      setError(err.message || 'Login failed');
    } finally {
      setLoading(false);
    }
  };

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const res = await api.organiserRegister({
        ...form,
        reception_capacity: Number(form.reception_capacity),
        reception_tables_count: Number(form.reception_tables_count),
        reception_seats_per_table: Number(form.reception_seats_per_table),
        reception_wheelchair_spaces: Number(form.reception_wheelchair_spaces),
        reception_emergency_tables: Number(form.reception_emergency_tables),
        reception_emergency_seats_per_table: Number(form.reception_emergency_seats_per_table),
        marriage_capacity: Number(form.marriage_capacity),
        marriage_tables_count: Number(form.marriage_tables_count),
        marriage_seats_per_table: Number(form.marriage_seats_per_table),
        marriage_wheelchair_spaces: Number(form.marriage_wheelchair_spaces),
        marriage_emergency_tables: Number(form.marriage_emergency_tables),
        marriage_emergency_seats_per_table: Number(form.marriage_emergency_seats_per_table),
        gifts: gifts.filter((g) => g.name.trim()),
      });
      setCreatedCode(res.wedding.organiser_code);
      setPendingSession(res);
    } catch (err: any) {
      setError(err.message || 'Could not create wedding event');
    } finally {
      setLoading(false);
    }
  };

  if (createdCode && pendingSession) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#FAF7F2] px-4 py-12">
        <div className="luxury-card w-full max-w-xl p-8 text-center md:p-10">
          <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-full bg-[#EAF5ED] text-[#356945]">
            <CheckCircle2 className="h-9 w-9" />
          </div>
          <h2 className="mt-5 font-display text-4xl font-semibold text-[#3A3127]">
            Your Wedding Studio Is Ready
          </h2>
          <p className="mt-2 text-sm text-[#6B5D4D]">
            Share this unique Wedding Organiser Code with your invited guests so they can register
            and receive their personal QR entry passes.
          </p>

          <div className="mt-6 rounded-2xl border border-[#C5A059]/45 bg-[#FBF3E0] p-6">
            <div className="text-[11px] font-bold uppercase tracking-[0.2em] text-[#9D7B3B]">
              Unique Wedding Organiser Code
            </div>
            <div className="mt-2 flex items-center justify-center gap-3 font-mono text-3xl font-bold text-[#3A3127]">
              {createdCode}
              <button
                onClick={() => navigator.clipboard.writeText(createdCode)}
                className="rounded-lg bg-white p-2 text-[#A47E3A] shadow-2xs hover:bg-[#EFE9DD]"
                title="Copy code"
              >
                <Copy className="h-4 w-4" />
              </button>
            </div>
          </div>

          <button
            onClick={() => {
              loginOrganiserSession(
                pendingSession.access_token,
                pendingSession.organiser,
                pendingSession.wedding,
              );
              onSuccess();
            }}
            className="champagne-btn mt-8 w-full rounded-full py-3.5 text-sm font-semibold"
          >
            Enter Organiser Dashboard
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[#FAF7F2]">
      <div className="mx-auto max-w-5xl px-4 py-8 md:px-8">
        <button
          onClick={onBack}
          className="mb-6 inline-flex items-center gap-2 rounded-full border border-[#E2D8C7] bg-white px-4 py-2 text-xs font-semibold text-[#5C4E3F] transition hover:bg-[#EFE9DD]"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to Home
        </button>

        <div className="mb-6 text-center">
          <div className="mx-auto mb-3 inline-flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-[#C5A059] to-[#A47E3A] text-white shadow-md">
            <Sparkles className="h-6 w-6" />
          </div>
          <h1 className="font-display text-4xl font-semibold text-[#3A3127] sm:text-5xl">
            Organiser <span className="italic text-[#A47E3A]">Portal</span>
          </h1>
          <p className="mt-2 text-sm text-[#6B5D4D]">
            Dedicated credentialed access for wedding hosts and authorised event planners
          </p>
          <FloralDivider className="mt-4" />
        </div>

        {/* Mode Switcher */}
        <div className="mx-auto mb-8 flex max-w-sm rounded-full border border-[#E2D8C7] bg-white p-1 shadow-2xs">
          <button
            onClick={() => {
              setMode('login');
              setError('');
            }}
            className={`flex-1 rounded-full py-2 text-xs font-semibold transition ${
              mode === 'login' ? 'champagne-btn' : 'text-[#6B5D4D] hover:text-[#3A3127]'
            }`}
          >
            Organiser Login
          </button>
          <button
            onClick={() => {
              setMode('register');
              setError('');
            }}
            className={`flex-1 rounded-full py-2 text-xs font-semibold transition ${
              mode === 'register' ? 'champagne-btn' : 'text-[#6B5D4D] hover:text-[#3A3127]'
            }`}
          >
            Create Wedding Event
          </button>
        </div>

        {error && (
          <div className="mx-auto mb-6 max-w-2xl rounded-2xl border border-[#EBC0C0] bg-[#FCEBEB] px-4 py-3 text-sm text-[#9E3535]">
            {error}
          </div>
        )}

        {mode === 'login' ? (
          <form onSubmit={handleLogin} className="luxury-card mx-auto max-w-lg space-y-5 p-8">
            <div>
              <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-[#6B5D4D]">
                Organiser Email
              </label>
              <input
                type="email"
                required
                value={loginEmail}
                onChange={(e) => setLoginEmail(e.target.value)}
                className="ivory-input w-full px-4 py-3 text-sm"
                placeholder="elena@wedwise.ai"
              />
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-[#6B5D4D]">
                Password
              </label>
              <input
                type="password"
                required
                value={loginPassword}
                onChange={(e) => setLoginPassword(e.target.value)}
                className="ivory-input w-full px-4 py-3 text-sm"
                placeholder="••••••••"
              />
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-[#6B5D4D]">
                Wedding Code (Optional if 1 event)
              </label>
              <input
                type="text"
                value={loginCode}
                onChange={(e) => setLoginCode(e.target.value.toUpperCase())}
                className="ivory-input w-full px-4 py-3 font-mono text-sm uppercase"
                placeholder="WED-2026-A82K9"
              />
            </div>

            <button
              type="submit"
              disabled={loading}
              className="champagne-btn w-full rounded-full py-3.5 text-sm font-semibold"
            >
              {loading ? 'Signing In...' : 'Sign In to Organiser Studio'}
            </button>

            <div className="rounded-xl border border-[#EFE9DD] bg-[#FBF9F5] p-3 text-center text-xs text-[#6B5D4D]">
              Demo Organiser pre-filled: <strong>elena@wedwise.ai</strong> / <strong>Wedding2026!</strong>
            </div>
          </form>
        ) : (
          <form onSubmit={handleRegister} className="luxury-card space-y-8 p-6 md:p-10">
            {/* Step 1: Organiser & Couple */}
            <div>
              <h3 className="font-display text-2xl font-semibold text-[#3A3127]">
                1. Organiser Account &amp; Celebration Details
              </h3>
              <div className="mt-4 grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-semibold text-[#6B5D4D]">Organiser's Name *</label>
                  <input required value={form.full_name} onChange={(e) => setField('full_name', e.target.value)} className="ivory-input w-full px-3.5 py-2.5 text-sm" placeholder="e.g. Sophia Laurent" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-[#6B5D4D]">Organiser Email *</label>
                  <input required type="email" value={form.email} onChange={(e) => setField('email', e.target.value)} className="ivory-input w-full px-3.5 py-2.5 text-sm" placeholder="sophia@example.com" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-[#6B5D4D]">Phone Number</label>
                  <input value={form.phone} onChange={(e) => setField('phone', e.target.value)} className="ivory-input w-full px-3.5 py-2.5 text-sm" placeholder="+91 98200 00000" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-[#6B5D4D]">Password (min 6 chars) *</label>
                  <input required minLength={6} type="password" value={form.password} onChange={(e) => setField('password', e.target.value)} className="ivory-input w-full px-3.5 py-2.5 text-sm" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-[#6B5D4D]">Wedding Title *</label>
                  <input required value={form.wedding_name} onChange={(e) => setField('wedding_name', e.target.value)} className="ivory-input w-full px-3.5 py-2.5 text-sm" placeholder="e.g. Maya & Rohan's Royal Wedding" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-[#6B5D4D]">Couple's Names *</label>
                  <input required value={form.couple_names} onChange={(e) => setField('couple_names', e.target.value)} className="ivory-input w-full px-3.5 py-2.5 text-sm" placeholder="Maya Sharma & Rohan Verma" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-[#6B5D4D]">Wedding Date *</label>
                  <input required type="date" value={form.wedding_date} onChange={(e) => setField('wedding_date', e.target.value)} className="ivory-input w-full px-3.5 py-2.5 text-sm" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-[#6B5D4D]">Marriage Venue *</label>
                  <input required value={form.marriage_venue} onChange={(e) => setField('marriage_venue', e.target.value)} className="ivory-input w-full px-3.5 py-2.5 text-sm" placeholder="Palace Courtyard Gardens" />
                </div>
              </div>
            </div>

            {/* Step 2: Reception Configuration */}
            <div className="border-t border-[#EFE9DD] pt-6">
              <h3 className="font-display text-2xl font-semibold text-[#3A3127]">
                2. Reception Venue &amp; Seating Capacity
              </h3>
              <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                <div>
                  <label className="mb-1 block text-xs font-semibold text-[#6B5D4D]">Reception Date *</label>
                  <input required type="date" value={form.reception_date} onChange={(e) => setField('reception_date', e.target.value)} className="ivory-input w-full px-3.5 py-2.5 text-sm" />
                </div>
                <div className="sm:col-span-2">
                  <label className="mb-1 block text-xs font-semibold text-[#6B5D4D]">Reception Venue *</label>
                  <input required value={form.reception_venue} onChange={(e) => setField('reception_venue', e.target.value)} className="ivory-input w-full px-3.5 py-2.5 text-sm" placeholder="Grand Ivory Ballroom" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-[#6B5D4D]">Total Seating Capacity</label>
                  <input type="number" min={10} value={form.reception_capacity} onChange={(e) => setField('reception_capacity', e.target.value)} className="ivory-input w-full px-3.5 py-2.5 text-sm" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-[#6B5D4D]">Number of Tables</label>
                  <input type="number" min={1} value={form.reception_tables_count} onChange={(e) => setField('reception_tables_count', e.target.value)} className="ivory-input w-full px-3.5 py-2.5 text-sm" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-[#6B5D4D]">Seats per Table</label>
                  <input type="number" min={2} max={24} value={form.reception_seats_per_table} onChange={(e) => setField('reception_seats_per_table', e.target.value)} className="ivory-input w-full px-3.5 py-2.5 text-sm" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-[#6B5D4D]">Available Wheelchair Spaces</label>
                  <input type="number" min={0} value={form.reception_wheelchair_spaces} onChange={(e) => setField('reception_wheelchair_spaces', e.target.value)} className="ivory-input w-full px-3.5 py-2.5 text-sm" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-[#6B5D4D]">Emergency Reserve Tables</label>
                  <input type="number" min={0} value={form.reception_emergency_tables} onChange={(e) => setField('reception_emergency_tables', e.target.value)} className="ivory-input w-full px-3.5 py-2.5 text-sm" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-[#6B5D4D]">Emergency Seats / Table</label>
                  <input type="number" min={2} value={form.reception_emergency_seats_per_table} onChange={(e) => setField('reception_emergency_seats_per_table', e.target.value)} className="ivory-input w-full px-3.5 py-2.5 text-sm" />
                </div>
              </div>
            </div>

            {/* Step 3: Initial Gift Preferences */}
            <div className="border-t border-[#EFE9DD] pt-6">
              <div className="flex items-center justify-between">
                <h3 className="flex items-center gap-2 font-display text-2xl font-semibold text-[#3A3127]">
                  <Gift className="h-5 w-5 text-[#A47E3A]" />
                  3. Optional Gift Preferences
                </h3>
                <button
                  type="button"
                  onClick={() => setGifts((prev) => [...prev, { name: '', category: 'Home Appliances', description: '' }])}
                  className="inline-flex items-center gap-1 rounded-full border border-[#C5A059]/40 bg-[#FBF3E0] px-3 py-1.5 text-xs font-semibold text-[#8E6B24]"
                >
                  <Plus className="h-3.5 w-3.5" /> Add Gift Idea
                </button>
              </div>
              <div className="mt-4 space-y-3">
                {gifts.map((g, idx) => (
                  <div key={idx} className="grid gap-3 rounded-2xl border border-[#EFE9DD] bg-[#FBF9F5] p-3 sm:grid-cols-12">
                    <input
                      value={g.name}
                      onChange={(e) => setGifts((prev) => prev.map((x, i) => (i === idx ? { ...x, name: e.target.value } : x)))}
                      placeholder="Gift name (e.g. Dining Set)"
                      className="ivory-input px-3 py-2 text-sm sm:col-span-4"
                    />
                    <select
                      value={g.category}
                      onChange={(e) => setGifts((prev) => prev.map((x, i) => (i === idx ? { ...x, category: e.target.value } : x)))}
                      className="ivory-input px-3 py-2 text-sm sm:col-span-3"
                    >
                      <option>Home Appliances</option>
                      <option>Kitchen Equipment</option>
                      <option>Furniture</option>
                      <option>Gift Vouchers</option>
                      <option>Home Decoration</option>
                      <option>Other</option>
                    </select>
                    <input
                      value={g.description}
                      onChange={(e) => setGifts((prev) => prev.map((x, i) => (i === idx ? { ...x, description: e.target.value } : x)))}
                      placeholder="Short note"
                      className="ivory-input px-3 py-2 text-sm sm:col-span-4"
                    />
                    <button
                      type="button"
                      onClick={() => setGifts((prev) => prev.filter((_, i) => i !== idx))}
                      className="flex items-center justify-center rounded-xl text-[#9E3535] hover:bg-[#FCEBEB] sm:col-span-1"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                ))}
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="champagne-btn w-full rounded-full py-3.5 text-sm font-semibold"
            >
              {loading ? 'Generating Wedding Studio...' : 'Create Wedding & Generate Unique Organiser Code'}
            </button>
          </form>
        )}
      </div>
    </div>
  );
}
