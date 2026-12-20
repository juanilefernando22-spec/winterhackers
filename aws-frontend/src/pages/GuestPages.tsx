import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AppShell, fmtDate, StatusBadge } from "../components/Layout";
import { useAuth } from "../context/AuthContext";
import { api, downloadAuthorizedFile, fetchAuthorizedBlobUrl } from "../services/api";
import type { AnnouncementItem, GuestRecord, Wedding } from "../types";

export const GuestDashboardPage: React.FC = () => {
  const { user } = useAuth();
  const [guest, setGuest] = useState<GuestRecord | null>(null);
  const [wedding, setWedding] = useState<Wedding | null>(null);
  const [anns, setAnns] = useState<AnnouncementItem[]>([]);
  const [qrUrl, setQrUrl] = useState("");
  const [err, setErr] = useState("");

  useEffect(() => {
    let active = true;
    let objectUrl = "";
    const load = async () => {
      try {
        const gid = (user as GuestRecord)?.id;
        if (!gid) return;
        const gRes = await api.getGuest(gid);
        if (!active) return;
        setGuest(gRes.guest);
        setWedding(gRes.wedding);
        const wRes = await api.getWedding(gRes.guest.wedding_id);
        if (active) setAnns(wRes.announcements || []);
        try {
          objectUrl = await fetchAuthorizedBlobUrl(`/api/guests/${gid}/qr`);
          if (active) setQrUrl(objectUrl);
        } catch {
          /* ignore */
        }
      } catch (ex) {
        if (active) setErr(ex instanceof Error ? ex.message : "Failed to load guest pass.");
      }
    };
    load();
    const timer = window.setInterval(load, 15000);
    return () => {
      active = false;
      window.clearInterval(timer);
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [user]);

  return (
    <AppShell>
      {err && <div className="alert alert-error">{err}</div>}
      {!guest || !wedding ? (
        <div className="loading-box"><span className="spinner" /> Loading your wedding pass...</div>
      ) : (
        <>
          <div className="page-head">
            <div>
              <span className="eyebrow">{wedding.couple_names}</span>
              <h1 className="mt-2">Welcome, {guest.full_name}</h1>
              <p>
                {wedding.wedding_name} &middot; Registration ID: <strong>{guest.registration_id}</strong>
              </p>
            </div>
            <button
              className="btn btn-primary"
              onClick={() => downloadAuthorizedFile(`/api/guests/${guest.id}/qr?download=1`, `wedwise-qr-${guest.registration_id}.svg`)}
            >
              Download QR Pass
            </button>
          </div>

          <div className="grid-2 mb-3">
            <div className="card card-gold text-center">
              <div className="text-xs font-bold text-muted" style={{ textTransform: "uppercase", letterSpacing: "0.1em" }}>
                Your Entrance QR Pass
              </div>
              <div className="qr-frame mt-2">
                {qrUrl ? <img src={qrUrl} alt="QR pass" width={210} height={210} /> : <span className="text-xs text-muted">Loading QR...</span>}
              </div>
              <div className="mt-2 flex gap-2" style={{ justifyContent: "center", flexWrap: "wrap" }}>
                <StatusBadge status={guest.reception_status} />
                <span className="badge badge-blush">{guest.attending_count} Attending</span>
                {guest.has_wheelchair && <span className="badge badge-blue">Wheelchair Reserved</span>}
              </div>
            </div>

            <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
              <div className="card">
                <div className="flex items-center justify-between mb-1">
                  <h3 style={{ fontSize: "1.15rem" }}>Reception Seating</h3>
                  <StatusBadge status={guest.reception_status} />
                </div>
                <div className="text-sm font-semibold mt-1" style={{ color: "var(--gold-dark)" }}>
                  {guest.reception_assignment?.assigned ? guest.reception_assignment.summary : "Seat allocation pending"}
                </div>
                <div className="text-xs text-muted mt-1">
                  {fmtDate(wedding.reception_date)} at {wedding.reception_time} &middot; {wedding.reception_venue}
                </div>
              </div>

              <div className="card card-blush" id="marriage">
                <div className="flex items-center justify-between mb-1">
                  <h3 style={{ fontSize: "1.15rem" }}>Marriage Ceremony Seating</h3>
                  <StatusBadge status={guest.marriage_status} />
                </div>
                <div className="text-sm font-semibold mt-1" style={{ color: "var(--gold-dark)" }}>
                  {guest.marriage_assignment?.assigned ? guest.marriage_assignment.summary : "Ceremony seating pending"}
                </div>
                <div className="text-xs text-muted mt-1">
                  {fmtDate(wedding.wedding_date)} at {wedding.marriage_time} &middot; {wedding.marriage_venue}
                </div>
              </div>
            </div>
          </div>

          <div className="grid-2">
            <div className="card">
              <h3 style={{ fontSize: "1.15rem" }} className="mb-2">Your Registration Details</h3>
              <div className="text-sm" style={{ display: "grid", gap: "0.4rem" }}>
                <div><strong>Invitation ID:</strong> {guest.invitation_id}</div>
                <div><strong>Mobile:</strong> {guest.phone}</div>
                <div><strong>Party Size:</strong> {guest.attending_count} (incl. {guest.family_count} family member(s))</div>
                <div><strong>Food Preference:</strong> {guest.food_preference}</div>
                <div><strong>Group:</strong> {guest.group_name || "—"}</div>
              </div>
              <p className="text-xs text-muted mt-2">
                Privacy guarantee: Backend RBAC strictly isolates your registration — no other guest can view it.
              </p>
            </div>

            <div className="card">
              <div className="flex items-center justify-between mb-2">
                <h3 style={{ fontSize: "1.15rem" }}>Announcements</h3>
                <Link className="btn btn-outline btn-sm" to="/gifts">View Gift Ideas</Link>
              </div>
              {anns.length ? (
                anns.map((a) => (
                  <div key={a.id} style={{ padding: "0.55rem 0", borderBottom: "1px solid var(--border)" }}>
                    <strong className="text-sm">{a.title}</strong>
                    <div className="text-xs text-muted">{a.body}</div>
                  </div>
                ))
              ) : (
                <p className="text-sm text-muted">No announcements yet.</p>
              )}
            </div>
          </div>
        </>
      )}
    </AppShell>
  );
};
