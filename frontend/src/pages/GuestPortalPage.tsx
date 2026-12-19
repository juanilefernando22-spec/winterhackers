import React, { useEffect, useState } from 'react';
import {
  Accessibility,
  CalendarHeart,
  Download,
  ExternalLink,
  Gift,
  LogOut,
  MapPin,
  Megaphone,
  QrCode,
  Sparkles,
} from 'lucide-react';
import { api } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { FloralDivider, StatusBadge } from '../components/ui/MotionPrimitives';

export function GuestPortalPage({ onExit }: { onExit: () => void }) {
  const { logoutGuest } = useAuth();
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [tab, setTab] = useState<'pass' | 'venues' | 'gifts'>('pass');

  useEffect(() => {
    const load = async () => {
      try {
        const res = await api.guestPortal();
        setData(res);
      } catch (err: any) {
        setError(err.message || 'Unable to load guest pass.');
      } finally {
        setLoading(false);
      }
    };
    load();
  }, []);

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#FAF7F2]">
        <div className="text-center font-display text-2xl text-[#9D7B3B]">Loading your invitation pass...</div>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#FAF7F2] px-4">
        <div className="luxury-card max-w-md p-8 text-center">
          <p className="text-sm text-[#9E3535]">{error || 'Session expired.'}</p>
          <button
            onClick={() => {
              logoutGuest();
              onExit();
            }}
            className="champagne-btn mt-4 rounded-full px-6 py-2.5 text-sm font-semibold"
          >
            Return to Guest Login
          </button>
        </div>
      </div>
    );
  }

  const { guest, wedding, qr_data_url, reception_seating, marriage_seating, gifts, announcements } = data;

  const downloadQR = () => {
    const link = document.createElement('a');
    link.href = qr_data_url;
    link.download = `WedWise-QR-${guest.registration_id}.png`;
    link.click();
  };

  return (
    <div className="min-h-screen bg-[#FAF7F2]">
      {/* Header */}
      <header className="border-b border-[#C5A059]/20 bg-white/85 backdrop-blur-md">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-4 py-4 md:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-[#C5A059] to-[#A47E3A] text-white">
              <Sparkles className="h-4 w-4" />
            </div>
            <div>
              <div className="font-display text-xl font-semibold text-[#3A3127]">{wedding.couple_names}</div>
              <div className="text-[11px] text-[#8A7B69]">Private Guest Portal</div>
            </div>
          </div>
          <button
            onClick={() => {
              logoutGuest();
              onExit();
            }}
            className="inline-flex items-center gap-1.5 rounded-full border border-[#E2D8C7] bg-white px-4 py-2 text-xs font-semibold text-[#6B5D4D] hover:bg-[#F9ECEE] hover:text-[#9D5962]"
          >
            <LogOut className="h-3.5 w-3.5" /> Sign Out
          </button>
        </div>
      </header>

      <div className="mx-auto max-w-5xl px-4 py-8 md:px-6">
        {/* Welcome banner */}
        <div className="mb-6 rounded-3xl border border-[#C5A059]/25 bg-gradient-to-r from-[#FFFDFA] via-[#FBF3E0]/60 to-[#F9ECEE]/55 p-6 text-center shadow-sm">
          <p className="text-xs font-bold uppercase tracking-[0.22em] text-[#9D7B3B]">
            With Warmest Compliments
          </p>
          <h1 className="mt-1 font-display text-4xl font-semibold text-[#3A3127]">
            Welcome, {guest.full_name}
          </h1>
          <div className="mt-3 flex flex-wrap items-center justify-center gap-2">
            <StatusBadge
              label={`Reception: ${guest.attendance_status}`}
              tone={guest.attendance_status === 'ARRIVED' ? 'green' : 'gold'}
            />
            <StatusBadge
              label={`Party of ${guest.attendees_count}`}
              tone="neutral"
            />
            {guest.accessibility?.requires_accessibility && (
              <StatusBadge
                label={`Wheelchair Assistance (${guest.accessibility.wheelchair_users_count})`}
                tone="blue"
              />
            )}
          </div>
          <FloralDivider className="mt-4" />
        </div>

        {/* Portal Tabs */}
        <div className="mx-auto mb-6 flex max-w-md rounded-full border border-[#E2D8C7] bg-white p-1 shadow-2xs">
          {[
            { id: 'pass', label: 'My QR Pass & Seats', icon: <QrCode className="h-3.5 w-3.5" /> },
            { id: 'venues', label: 'Venues & Updates', icon: <CalendarHeart className="h-3.5 w-3.5" /> },
            { id: 'gifts', label: 'Gift Ideas', icon: <Gift className="h-3.5 w-3.5" /> },
          ].map((t) => (
            <button
              key={t.id}
              onClick={() => setTab(t.id as any)}
              className={`flex flex-1 items-center justify-center gap-1.5 rounded-full py-2 text-xs font-semibold transition ${
                tab === t.id ? 'champagne-btn' : 'text-[#6B5D4D] hover:text-[#3A3127]'
              }`}
            >
              {t.icon}
              {t.label}
            </button>
          ))}
        </div>

        {tab === 'pass' && (
          <div className="grid gap-6 md:grid-cols-12">
            {/* QR Card */}
            <div className="luxury-card p-6 text-center md:col-span-5">
              <div className="text-xs font-bold uppercase tracking-[0.2em] text-[#9D7B3B]">
                Entrance QR Code
              </div>
              <div className="mx-auto mt-4 inline-block rounded-3xl border border-[#C5A059]/35 bg-white p-4 shadow-sm">
                <img src={qr_data_url} alt="Your QR pass" className="h-48 w-48 rounded-lg" />
              </div>
              <div className="mt-3 font-mono text-sm font-bold text-[#3A3127]">
                {guest.registration_id}
              </div>
              <p className="mt-1 text-xs text-[#6B5D4D]">
                Invitation ID: <strong>{guest.invitation_id}</strong>
              </p>
              <button
                onClick={downloadQR}
                className="champagne-btn mt-5 inline-flex w-full items-center justify-center gap-2 rounded-full py-2.5 text-sm font-semibold"
              >
                <Download className="h-4 w-4" />
                Download QR Pass
              </button>
              <p className="mt-3 text-[11px] text-[#7A6B5A]">
                Show this code at the entrance desk for express check-in and table escort.
              </p>
            </div>

            {/* Assigned Tables & Seats */}
            <div className="space-y-5 md:col-span-7">
              <div className="luxury-card p-6">
                <h3 className="font-display text-2xl font-semibold text-[#3A3127]">
                  Reception Seating Assignment
                </h3>
                <p className="text-xs text-[#6B5D4D]">
                  {wedding.reception_date} · {wedding.reception_time} · {wedding.reception_venue}
                </p>
                {reception_seating.length > 0 ? (
                  <div className="mt-4 space-y-3">
                    {reception_seating.map((t: any) => (
                      <div key={t.table_code} className="rounded-2xl border border-[#C5A059]/30 bg-[#FBF9F5] p-4">
                        <div className="flex items-center justify-between">
                          <div>
                            <div className="font-display text-xl font-semibold text-[#3A3127]">
                              Table {t.table_code} — {t.table_label}
                            </div>
                            <div className="text-xs text-[#6B5D4D]">{t.zone}</div>
                          </div>
                          {t.is_accessible && (
                            <span className="inline-flex items-center gap-1 rounded-full bg-[#EBF2F8] px-2.5 py-1 text-[11px] font-semibold text-[#2F6189]">
                              <Accessibility className="h-3.5 w-3.5" /> Accessible
                            </span>
                          )}
                        </div>
                        <div className="mt-3 flex flex-wrap gap-2">
                          {t.seats.map((s: any) => (
                            <span
                              key={s.seat_label}
                              className={`rounded-full px-3 py-1 text-xs font-semibold ${
                                s.is_wheelchair_seat
                                  ? 'bg-[#4D7EA8] text-white'
                                  : 'bg-white text-[#3A3127] ring-1 ring-[#E2D8C7]'
                              }`}
                            >
                              Seat #{s.seat_number} {s.is_wheelchair_seat ? '(Wheelchair)' : ''}
                            </span>
                          ))}
                        </div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="mt-4 rounded-2xl border border-dashed border-[#E2D8C7] p-4 text-sm text-[#7A6B5A]">
                    Your table assignment is being finalised by the wedding organiser and will appear here shortly.
                  </div>
                )}
              </div>

              {guest.attending_marriage && (
                <div className="luxury-card p-6">
                  <h3 className="font-display text-2xl font-semibold text-[#3A3127]">
                    Marriage Ceremony Assignment
                  </h3>
                  <p className="text-xs text-[#6B5D4D]">
                    {wedding.wedding_date} · {wedding.wedding_time} · {wedding.marriage_venue}
                  </p>
                  {marriage_seating.length > 0 ? (
                    <div className="mt-4 space-y-3">
                      {marriage_seating.map((t: any) => (
                        <div key={t.table_code} className="rounded-2xl border border-[#C98D94]/30 bg-[#F9ECEE]/55 p-4">
                          <div className="font-display text-xl font-semibold text-[#3A3127]">
                            Table {t.table_code} — {t.table_label}
                          </div>
                          <div className="text-xs text-[#6B5D4D]">{t.zone}</div>
                          <div className="mt-2 flex flex-wrap gap-2">
                            {t.seats.map((s: any) => (
                              <span key={s.seat_label} className="rounded-full bg-white px-3 py-1 text-xs font-semibold text-[#3A3127] ring-1 ring-[#E2D8C7]">
                                Seat #{s.seat_number}
                              </span>
                            ))}
                          </div>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <div className="mt-3 text-sm italic text-[#7A6B5A]">Pending ceremony allocation.</div>
                  )}
                </div>
              )}

              {/* Own Registration Summary */}
              <div className="luxury-card p-5">
                <h4 className="font-display text-lg font-semibold text-[#3A3127]">Your Private Registration Details</h4>
                <div className="mt-3 grid gap-2 text-xs text-[#5C4E3F] sm:grid-cols-2">
                  <div><strong>Mobile:</strong> {guest.mobile_number}</div>
                  <div><strong>Food Preference:</strong> {guest.food_preference}</div>
                  <div><strong>Family Group:</strong> {guest.family_group_name || '—'}</div>
                  <div><strong>Accompanying Members:</strong> {guest.family_members_count}</div>
                </div>
              </div>
            </div>
          </div>
        )}

        {tab === 'venues' && (
          <div className="space-y-6">
            <div className="grid gap-5 md:grid-cols-2">
              <div className="luxury-card overflow-hidden">
                <img src="/images/ceremony-hero.jpg" alt="Marriage Venue" className="h-44 w-full object-cover" />
                <div className="p-5">
                  <StatusBadge label="Marriage Ceremony" tone="blush" />
                  <h3 className="mt-2 font-display text-2xl font-semibold text-[#3A3127]">{wedding.marriage_venue}</h3>
                  <p className="mt-1 flex items-center gap-1.5 text-xs text-[#6B5D4D]">
                    <MapPin className="h-3.5 w-3.5 text-[#A47E3A]" /> {wedding.marriage_address || 'Main Venue Address'}
                  </p>
                  <p className="mt-2 text-xs font-medium text-[#3A3127]">
                    {wedding.wedding_date} · {wedding.wedding_time}
                  </p>
                </div>
              </div>
              <div className="luxury-card overflow-hidden">
                <img src="/images/reception-hero.jpg" alt="Reception Venue" className="h-44 w-full object-cover" />
                <div className="p-5">
                  <StatusBadge label="Grand Reception" tone="gold" />
                  <h3 className="mt-2 font-display text-2xl font-semibold text-[#3A3127]">{wedding.reception_venue}</h3>
                  <p className="mt-1 flex items-center gap-1.5 text-xs text-[#6B5D4D]">
                    <MapPin className="h-3.5 w-3.5 text-[#A47E3A]" /> {wedding.reception_address || 'Grand Reception Hall'}
                  </p>
                  <p className="mt-2 text-xs font-medium text-[#3A3127]">
                    {wedding.reception_date} · {wedding.reception_time}
                  </p>
                </div>
              </div>
            </div>

            {announcements.length > 0 && (
              <div className="luxury-card p-6">
                <h3 className="flex items-center gap-2 font-display text-2xl font-semibold text-[#3A3127]">
                  <Megaphone className="h-5 w-5 text-[#A47E3A]" /> Event Announcements
                </h3>
                <div className="mt-4 space-y-3">
                  {announcements.map((a: any) => (
                    <div key={a.id} className="rounded-2xl border border-[#EFE9DD] bg-[#FBF9F5] p-4">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-[#3A3127]">{a.title}</span>
                        <StatusBadge label={a.priority} tone={a.priority === 'IMPORTANT' ? 'blush' : 'neutral'} />
                      </div>
                      <p className="mt-1 text-sm text-[#6B5D4D]">{a.message}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {tab === 'gifts' && (
          <div className="space-y-6">
            <div className="luxury-card overflow-hidden">
              <div className="grid items-center md:grid-cols-5">
                <img src="/images/gift-showcase.jpg" alt="Gift registry" className="h-48 w-full object-cover md:col-span-2 md:h-full" />
                <div className="p-6 md:col-span-3">
                  <StatusBadge label="Optional Suggestions Only" tone="gold" />
                  <h2 className="mt-2 font-display text-3xl font-semibold text-[#3A3127]">
                    Gift Ideas &amp; Wishes
                  </h2>
                  <p className="mt-2 text-sm leading-relaxed text-[#6B5D4D]">
                    {wedding.gift_intro_note}
                  </p>
                  <p className="mt-2 text-xs italic text-[#8A7B69]">
                    Please note: These are purely optional suggestions, never mandatory.
                  </p>
                </div>
              </div>
            </div>

            <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
              {gifts.map((g: any) => (
                <div key={g.id} className="luxury-card flex flex-col overflow-hidden p-5">
                  {g.image_url && (
                    <img src={g.image_url} alt={g.name} className="mb-4 h-36 w-full rounded-2xl object-cover" />
                  )}
                  <StatusBadge label={g.category} tone="neutral" />
                  <h3 className="mt-2 font-display text-2xl font-semibold text-[#3A3127]">{g.name}</h3>
                  {g.estimated_price && (
                    <div className="mt-1 text-xs font-semibold text-[#A47E3A]">{g.estimated_price}</div>
                  )}
                  <p className="mt-2 flex-1 text-xs leading-relaxed text-[#6B5D4D]">{g.description}</p>
                  {g.external_link && (
                    <a
                      href={g.external_link}
                      target="_blank"
                      rel="noreferrer"
                      className="mt-4 inline-flex items-center gap-1 text-xs font-semibold text-[#9D7B3B] hover:underline"
                    >
                      View Suggestion Link <ExternalLink className="h-3 w-3" />
                    </a>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
