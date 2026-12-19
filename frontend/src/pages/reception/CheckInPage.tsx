import React, { useEffect, useState } from 'react';
import { Accessibility, AlertTriangle, CheckCircle2, QrCode, Search, UserCheck } from 'lucide-react';
import { api } from '../../api/client';
import type { EventSection } from '../../types';
import { QRScannerBox } from '../../components/qr/QRScannerModal';
import { StatusBadge } from '../../components/ui/MotionPrimitives';

interface CheckInPageProps {
  section: EventSection;
  onRefresh: () => Promise<void>;
  onToast: (msg: string, tone?: 'success' | 'error') => void;
}

export function CheckInPage({ section, onRefresh, onToast }: CheckInPageProps) {
  const [manualInput, setManualInput] = useState('');
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState<any[]>([]);
  const [recent, setRecent] = useState<any[]>([]);
  const [result, setResult] = useState<any>(null);
  const [error, setError] = useState('');

  const loadRecent = async () => {
    try {
      const items = await api.recentCheckIns(section);
      setRecent(items);
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    loadRecent();
  }, [section]);

  const handleQRScan = async (decoded: string) => {
    setError('');
    setResult(null);
    try {
      const res = await api.checkInQR(decoded, section);
      setResult(res);
      await loadRecent();
      await onRefresh();
      onToast(res.message, res.already_checked_in ? 'error' : 'success');
    } catch (err: any) {
      setError(err.message || 'QR verification failed');
    }
  };

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!searchQuery.trim()) return;
    setError('');
    try {
      const res = await api.searchCheckIn(searchQuery.trim(), section);
      setSearchResults(res);
    } catch (err: any) {
      setError(err.message);
    }
  };

  const handleManualCheckIn = async (guestId: number) => {
    setError('');
    setResult(null);
    try {
      const res = await api.checkInManual(guestId, section);
      setResult(res);
      setSearchResults((prev) =>
        prev.map((g) => (g.id === guestId ? { ...g, attendance_status: 'ARRIVED' } : g)),
      );
      await loadRecent();
      await onRefresh();
      onToast(res.message, res.already_checked_in ? 'error' : 'success');
    } catch (err: any) {
      setError(err.message);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="font-display text-3xl font-semibold text-[#3A3127]">
          QR Entrance Check-In &amp; Manual Desk
        </h2>
        <p className="text-xs text-[#6B5D4D]">
          Scan a guest QR pass to verify registration, display assigned table &amp; seat numbers, and mark as ARRIVED. Duplicate check-ins are blocked automatically.
        </p>
      </div>

      {/* Live Verification Result Banner */}
      {result && (
        <div
          className={`rounded-3xl border-2 p-6 shadow-md ${
            result.already_checked_in
              ? 'border-[#C5A059] bg-[#FBF3E0]'
              : 'border-[#5A8F69] bg-[#EAF5ED]'
          }`}
        >
          <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
            <div className="flex items-start gap-3">
              {result.already_checked_in ? (
                <AlertTriangle className="mt-0.5 h-7 w-7 shrink-0 text-[#9D7B3B]" />
              ) : (
                <CheckCircle2 className="mt-0.5 h-7 w-7 shrink-0 text-[#356945]" />
              )}
              <div>
                <div className="text-xs font-bold uppercase tracking-wider text-[#5C4E3F]">
                  {result.already_checked_in ? 'Duplicate Check-In Prevented' : 'Guest Marked As Arrived'}
                </div>
                <h3 className="font-display text-3xl font-semibold text-[#3A3127]">
                  {result.guest.full_name}
                </h3>
                <p className="mt-0.5 text-sm text-[#5C4E3F]">{result.message}</p>
              </div>
            </div>
            <div className="flex flex-wrap gap-2">
              {result.seating?.length > 0 ? (
                result.seating.map((t: any) => (
                  <div key={t.table_code} className="rounded-2xl border border-[#C5A059]/35 bg-white px-4 py-2.5 text-center shadow-2xs">
                    <div className="font-mono text-sm font-bold text-[#3A3127]">{t.table_code}</div>
                    <div className="text-[11px] text-[#6B5D4D]">{t.table_label}</div>
                    <div className="mt-1 text-[10px] font-semibold text-[#A47E3A]">
                      Seats: {t.seats.map((s: any) => `#${s.seat_number}${s.is_wheelchair ? ' WC' : ''}`).join(', ')}
                    </div>
                  </div>
                ))
              ) : (
                <StatusBadge label="No Table Assigned Yet" tone="red" />
              )}
            </div>
          </div>
        </div>
      )}

      {error && (
        <div className="rounded-2xl border border-[#EBC0C0] bg-[#FCEBEB] px-4 py-3 text-sm text-[#9E3535]">
          {error}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Left: Camera / File / Paste QR */}
        <div className="luxury-card space-y-5 p-6">
          <div className="flex items-center gap-2">
            <QrCode className="h-5 w-5 text-[#A47E3A]" />
            <h3 className="font-display text-2xl font-semibold text-[#3A3127]">Scan QR Code</h3>
          </div>
          <QRScannerBox onScan={handleQRScan} />
          <div className="border-t border-[#EFE9DD] pt-4">
            <label className="mb-1.5 block text-xs font-semibold text-[#6B5D4D]">
              Or paste Registration ID / QR payload
            </label>
            <div className="flex gap-2">
              <input
                value={manualInput}
                onChange={(e) => setManualInput(e.target.value)}
                placeholder="e.g. INV-104 or WWG-A82K-..."
                className="ivory-input flex-1 px-3.5 py-2.5 text-sm"
              />
              <button
                onClick={() => manualInput.trim() && handleQRScan(manualInput.trim())}
                className="champagne-btn rounded-xl px-5 text-xs font-semibold"
              >
                Verify
              </button>
            </div>
          </div>
        </div>

        {/* Right: Manual Guest Registration Fallback */}
        <div className="luxury-card space-y-5 p-6">
          <div className="flex items-center gap-2">
            <UserCheck className="h-5 w-5 text-[#356945]" />
            <h3 className="font-display text-2xl font-semibold text-[#3A3127]">
              Manual Guest Check-In
            </h3>
          </div>
          <p className="text-xs text-[#6B5D4D]">
            Lost QR code? Search by guest name, invitation ID, registration ID, or registered mobile number.
          </p>
          <form onSubmit={handleSearch} className="flex gap-2">
            <div className="relative flex-1">
              <Search className="absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[#9A8A77]" />
              <input
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Name, INV-104, or mobile number..."
                className="ivory-input w-full py-2.5 pl-10 pr-4 text-sm"
              />
            </div>
            <button type="submit" className="rounded-xl bg-[#3A3127] px-5 text-xs font-semibold text-white hover:bg-[#2A231B]">
              Find
            </button>
          </form>

          <div className="max-h-80 space-y-2.5 overflow-y-auto pr-1">
            {searchResults.map((g) => (
              <div key={g.id} className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#EFE9DD] bg-[#FBF9F5] p-3.5">
                <div>
                  <div className="flex items-center gap-2 font-semibold text-[#3A3127]">
                    {g.full_name}
                    {g.wheelchair_users_count > 0 && <Accessibility className="h-3.5 w-3.5 text-[#2F6189]" />}
                  </div>
                  <div className="text-[11px] text-[#6B5D4D]">
                    {g.invitation_id} · {g.mobile_number} · Party of {g.attendees_count}
                  </div>
                  {g.seating?.length > 0 && (
                    <div className="mt-1 text-[11px] font-medium text-[#A47E3A]">
                      Table {g.seating.map((s: any) => s.table_code).join(', ')}
                    </div>
                  )}
                </div>
                {g.attendance_status === 'ARRIVED' || g.attendance_status === 'WALK_IN' ? (
                  <StatusBadge label="Already Arrived" tone="green" />
                ) : (
                  <button
                    onClick={() => handleManualCheckIn(g.id)}
                    className="champagne-btn rounded-full px-4 py-1.5 text-xs font-semibold"
                  >
                    Mark Arrived
                  </button>
                )}
              </div>
            ))}
            {searchResults.length === 0 && (
              <div className="rounded-2xl border border-dashed border-[#E2D8C7] py-10 text-center text-xs text-[#8A7B69]">
                Search for a guest above to perform manual verification.
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Recent Check-ins */}
      <div className="luxury-card p-6">
        <h3 className="font-display text-2xl font-semibold text-[#3A3127]">Recent Entrance Check-Ins</h3>
        <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {recent.map((r) => (
            <div key={r.id} className="rounded-2xl border border-[#EFE9DD] bg-[#FBF9F5] p-3.5 text-xs">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-[#3A3127]">{r.guest_name}</span>
                <StatusBadge label={r.method.replace('_', ' ')} tone="green" />
              </div>
              <div className="mt-1 text-[#6B5D4D]">
                {r.arrived_count} arrived · {r.seating?.map((s: any) => s.table_code).join(', ') || 'Unassigned'}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
