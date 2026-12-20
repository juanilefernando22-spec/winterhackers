import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Navbar } from "../components/Layout";
import { useAuth } from "../context/AuthContext";
import { api, fetchAuthorizedBlobUrl, downloadAuthorizedFile } from "../services/api";
import type { GuestRecord, Wedding } from "../types";

export const LandingPage: React.FC = () => {
  const { health } = useAuth();
  return (
    <>
      <Navbar />
      <section className="hero">
        <div className="container">
          <div className="hero-card">
            <span className="eyebrow">✦ Smart Wedding Seating Planner</span>
            <h1>
              Effortless Elegance for Every <em>Celebration Seat</em>
            </h1>
            <div className="floral-divider">✦</div>
            <p className="hero-sub">
              WedWise AI orchestrates wedding receptions and marriage ceremonies with deterministic
              constraint-solving seating, Amazon Bedrock recommendations, dedicated wheelchair &amp;
              priority zones, instant QR check-in, overflow alerts, and table damage recovery.
            </p>
            <div className="hero-actions">
              <Link className="btn btn-primary btn-lg" to="/organiser/login">
                Organiser Login
              </Link>
              <Link className="btn btn-dark btn-lg" to="/guest/register">
                Guest Registration &amp; QR
              </Link>
              <Link className="btn btn-outline btn-lg" to="/guest/login">
                Guest Sign In
              </Link>
            </div>
            <div className="flex gap-2 flex-wrap mt-3" style={{ justifyContent: "center" }}>
              <span className={`badge ${health?.database_connected ? "badge-green" : "badge-red"}`}>
                DB: {health?.services.database || "Offline"}
              </span>
              <span className={`badge ${health?.services.cognito_configured ? "badge-green" : "badge-gold"}`}>
                Cognito: {health?.services.cognito_configured ? "Connected" : health?.services.dev_local_auth ? "Dev Auth" : "Pending Config"}
              </span>
              <span className={`badge ${health?.services.s3_configured ? "badge-green" : "badge-grey"}`}>
                S3: {health?.services.s3_configured ? "Connected" : "Pending Config"}
              </span>
              <span className={`badge ${health?.services.bedrock_configured ? "badge-green" : "badge-grey"}`}>
                Bedrock: {health?.services.bedrock_configured ? "Connected" : "Optional / Pending"}
              </span>
            </div>
          </div>
        </div>
      </section>

      <section className="section">
        <div className="container">
          <div className="grid-3">
            <div className="card card-hover card-gold">
              <h3 style={{ fontSize: "1.22rem" }}>Constraint-Safe AI Seating</h3>
              <p className="text-sm text-muted mt-1">
                Deterministic SQL-transactional solver guarantees zero double-bookings, capacity
                enforcement, wheelchair reservations, and priority front rows — enhanced by optional
                Amazon Bedrock insights.
              </p>
            </div>
            <div className="card card-hover card-blush">
              <h3 style={{ fontSize: "1.22rem" }}>QR Entrance Check-In</h3>
              <p className="text-sm text-muted mt-1">
                Registered guests receive a standards-compliant SVG QR pass. Entrance staff scan
                or manually search by name, invitation ID, or mobile number while preventing duplicates.
              </p>
            </div>
            <div className="card card-hover card-gold">
              <h3 style={{ fontSize: "1.22rem" }}>Overflow &amp; Damage Alerts</h3>
              <p className="text-sm text-muted mt-1">
                Walk-in surges trigger approval-gated emergency tables, while damaged tables raise
                red alerts with validated replacement seating plans before moving any guest.
              </p>
            </div>
          </div>
        </div>
      </section>

      <footer className="footer">
        <div className="container flex items-center justify-between flex-wrap gap-2">
          <div>
            <strong style={{ fontFamily: "var(--font-serif)", color: "var(--charcoal)" }}>
              WedWise <span style={{ color: "var(--gold-dark)" }}>AI</span>
            </strong>{" "}
            — AWS-Powered Smart Wedding Seating Planner
          </div>
          <div>Amplify &middot; App Runner &middot; RDS &middot; Cognito &middot; S3 &middot; Bedrock</div>
        </div>
      </footer>
    </>
  );
};

export const OrganiserLoginPage: React.FC = () => {
  const { setSession, showToast } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [weddingCode, setWeddingCode] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr("");
    setBusy(true);
    try {
      const res = await api.login({
        role: "organiser",
        email: email.trim(),
        password,
        wedding_code: weddingCode.trim().toUpperCase() || undefined,
      });
      setSession({
        role: "organiser",
        authProvider: res.auth_provider,
        user: res.user,
        wedding: res.wedding,
        weddings: res.weddings,
        idToken: res.tokens.id_token,
        accessToken: res.tokens.access_token,
      });
      showToast("Welcome back to WedWise AI!");
      navigate("/reception/overview");
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Sign-in failed.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <Navbar />
      <div className="auth-shell">
        <div className="auth-card">
          <div className="auth-header">
            <span className="eyebrow">Organiser Portal</span>
            <h1>Organiser Sign In</h1>
            <p>Access Reception, Marriage seating, QR Check-In, and Gift Ideas.</p>
          </div>
          {err && <div className="alert alert-error">{err}</div>}
          <form onSubmit={onSubmit}>
            <div className="form-group">
              <label className="form-label" htmlFor="ol-email">Email Address</label>
              <input className="form-input" id="ol-email" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="organiser@wedding.com" />
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="ol-pass">Password</label>
              <input className="form-input" id="ol-pass" type="password" required value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Enter password" />
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="ol-code">Wedding Code <span className="text-muted">(optional)</span></label>
              <input className="form-input" id="ol-code" value={weddingCode} onChange={(e) => setWeddingCode(e.target.value)} placeholder="e.g. WED-2026-A82K9" style={{ textTransform: "uppercase" }} />
            </div>
            <button className="btn btn-primary btn-block" disabled={busy} type="submit">
              {busy ? "Signing In..." : "Sign In to Organiser Console"}
            </button>
          </form>
          <p className="text-center text-sm text-muted mt-3">
            Setting up a new wedding? <Link to="/organiser/register" style={{ color: "var(--gold-dark)", fontWeight: 700 }}>Create Wedding Event</Link>
            <br />
            Are you a guest? <Link to="/guest/login" style={{ color: "var(--blush-text)", fontWeight: 600 }}>Go to Guest Portal</Link>
          </p>
        </div>
      </div>
    </>
  );
};

export const OrganiserRegisterPage: React.FC = () => {
  const { setSession, showToast } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({
    full_name: "",
    email: "",
    phone: "",
    password: "",
    wedding_name: "",
    couple_names: "",
    wedding_date: "2026-12-27",
    reception_date: "2026-12-27",
    marriage_venue: "",
    reception_venue: "",
    normal_tables_count: 6,
    seats_per_table: 8,
    wheelchair_spaces: 4,
    emergency_tables_count: 2,
    gift_notes: "",
  });
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  const set = (k: string, v: string | number) => setForm((p) => ({ ...p, [k]: v }));

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr("");
    setBusy(true);
    try {
      const res = await api.organiserRegister({
        ...form,
        normal_tables_count: Number(form.normal_tables_count),
        seats_per_table: Number(form.seats_per_table),
        wheelchair_spaces: Number(form.wheelchair_spaces),
        emergency_tables_count: Number(form.emergency_tables_count),
      });
      setSession({
        role: "organiser",
        authProvider: res.auth_provider,
        user: res.user,
        wedding: res.wedding,
        idToken: res.tokens.id_token,
        accessToken: res.tokens.access_token,
      });
      showToast(`Wedding created! Code: ${res.wedding?.wedding_code || ""}`);
      navigate("/reception/overview");
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Registration failed.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <Navbar />
      <div className="auth-shell">
        <div className="auth-card wide">
          <div className="auth-header">
            <span className="eyebrow">New Wedding Setup</span>
            <h1>Create Wedding Event &amp; Organiser Account</h1>
            <p>A unique Wedding Code will be generated and saved in PostgreSQL.</p>
          </div>
          {err && <div className="alert alert-error">{err}</div>}
          <form onSubmit={onSubmit}>
            <div className="form-row-3">
              <div className="form-group"><label className="form-label">Organiser Name</label><input className="form-input" required value={form.full_name} onChange={(e) => set("full_name", e.target.value)} /></div>
              <div className="form-group"><label className="form-label">Email Address</label><input className="form-input" type="email" required value={form.email} onChange={(e) => set("email", e.target.value)} /></div>
              <div className="form-group"><label className="form-label">Phone Number</label><input className="form-input" required value={form.phone} onChange={(e) => set("phone", e.target.value)} /></div>
            </div>
            <div className="form-row-3">
              <div className="form-group"><label className="form-label">Password</label><input className="form-input" type="password" required value={form.password} onChange={(e) => set("password", e.target.value)} placeholder="Min. 8 chars & 1 number" /></div>
              <div className="form-group"><label className="form-label">Wedding Name</label><input className="form-input" required value={form.wedding_name} onChange={(e) => set("wedding_name", e.target.value)} /></div>
              <div className="form-group"><label className="form-label">Couple's Names</label><input className="form-input" required value={form.couple_names} onChange={(e) => set("couple_names", e.target.value)} /></div>
            </div>
            <div className="form-row">
              <div className="form-group"><label className="form-label">Marriage Date</label><input className="form-input" type="date" required value={form.wedding_date} onChange={(e) => set("wedding_date", e.target.value)} /></div>
              <div className="form-group"><label className="form-label">Reception Date</label><input className="form-input" type="date" required value={form.reception_date} onChange={(e) => set("reception_date", e.target.value)} /></div>
            </div>
            <div className="form-row">
              <div className="form-group"><label className="form-label">Marriage Venue</label><input className="form-input" required value={form.marriage_venue} onChange={(e) => set("marriage_venue", e.target.value)} /></div>
              <div className="form-group"><label className="form-label">Reception Venue</label><input className="form-input" required value={form.reception_venue} onChange={(e) => set("reception_venue", e.target.value)} /></div>
            </div>
            <div className="form-row-3">
              <div className="form-group"><label className="form-label">Tables</label><input className="form-input" type="number" min={1} max={40} value={form.normal_tables_count} onChange={(e) => set("normal_tables_count", e.target.value)} /></div>
              <div className="form-group"><label className="form-label">Seats / Table</label><input className="form-input" type="number" min={2} max={24} value={form.seats_per_table} onChange={(e) => set("seats_per_table", e.target.value)} /></div>
              <div className="form-group"><label className="form-label">Wheelchair Spaces</label><input className="form-input" type="number" min={0} max={40} value={form.wheelchair_spaces} onChange={(e) => set("wheelchair_spaces", e.target.value)} /></div>
            </div>
            <div className="form-row">
              <div className="form-group"><label className="form-label">Emergency Reserve Tables</label><input className="form-input" type="number" min={0} max={10} value={form.emergency_tables_count} onChange={(e) => set("emergency_tables_count", e.target.value)} /></div>
              <div className="form-group"><label className="form-label">Gift Preference Note</label><input className="form-input" value={form.gift_notes} onChange={(e) => set("gift_notes", e.target.value)} /></div>
            </div>
            <button className="btn btn-primary btn-block" disabled={busy} type="submit">
              {busy ? "Creating Wedding..." : "Create Wedding & Generate Unique Code"}
            </button>
          </form>
        </div>
      </div>
    </>
  );
};

export const GuestLoginPage: React.FC = () => {
  const { setSession, showToast } = useAuth();
  const navigate = useNavigate();
  const [weddingCode, setWeddingCode] = useState("");
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr("");
    setBusy(true);
    try {
      const res = await api.login({
        role: "guest",
        wedding_code: weddingCode.trim().toUpperCase(),
        identifier: identifier.trim(),
        password,
      });
      setSession({
        role: "guest",
        authProvider: res.auth_provider,
        user: res.user,
        wedding: res.wedding,
        idToken: res.tokens.id_token,
        accessToken: res.tokens.access_token,
      });
      showToast("Welcome! Opening your guest pass.");
      navigate("/guest/dashboard");
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Guest sign-in failed.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <Navbar />
      <div className="auth-shell">
        <div className="auth-card">
          <div className="auth-header">
            <span className="eyebrow">Guest Portal</span>
            <h1>Guest Sign In</h1>
            <p>View your QR pass, assigned table, venues, and optional gift ideas.</p>
          </div>
          {err && <div className="alert alert-error">{err}</div>}
          <form onSubmit={onSubmit}>
            <div className="form-group"><label className="form-label">Wedding Code</label><input className="form-input" required value={weddingCode} onChange={(e) => setWeddingCode(e.target.value)} style={{ textTransform: "uppercase" }} placeholder="e.g. WED-2026-A82K9" /></div>
            <div className="form-group"><label className="form-label">Invitation ID or Mobile Number</label><input className="form-input" required value={identifier} onChange={(e) => setIdentifier(e.target.value)} placeholder="e.g. INV-101 or 9840100001" /></div>
            <div className="form-group"><label className="form-label">Password</label><input className="form-input" type="password" required value={password} onChange={(e) => setPassword(e.target.value)} /></div>
            <button className="btn btn-primary btn-block" disabled={busy} type="submit">
              {busy ? "Signing In..." : "Open My Guest Pass"}
            </button>
          </form>
          <p className="text-center text-sm text-muted mt-3">
            Haven't registered yet? <Link to="/guest/register" style={{ color: "var(--gold-dark)", fontWeight: 700 }}>Register &amp; Get QR Code</Link>
          </p>
        </div>
      </div>
    </>
  );
};

export const GuestRegisterPage: React.FC = () => {
  const { setSession, showToast } = useAuth();
  const [form, setForm] = useState({
    wedding_code: "",
    full_name: "",
    invitation_id: "",
    phone: "",
    password: "",
    attending_count: 2,
    family_count: 1,
    has_wheelchair: false,
    wheelchair_count: 1,
    assistance_count: 1,
    accessible_guest_names: "",
    accessibility_notes: "",
    food_preference: "Vegetarian",
    group_name: "",
    family_seating_pref: "",
  });
  const [codeCheck, setCodeCheck] = useState<{ ok: boolean; msg: string } | null>(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState<{ guest: GuestRecord; wedding: Wedding; qrUrl: string } | null>(null);

  const set = (k: string, v: string | number | boolean) => setForm((p) => ({ ...p, [k]: v }));

  const verifyCode = async () => {
    setCodeCheck(null);
    try {
      const res = await api.validateWeddingCode(form.wedding_code.trim().toUpperCase());
      setCodeCheck({ ok: true, msg: `Verified: ${res.wedding.couple_names} — ${res.wedding.wedding_name}` });
    } catch (ex) {
      setCodeCheck({ ok: false, msg: ex instanceof Error ? ex.message : "Invalid code." });
    }
  };

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr("");
    setBusy(true);
    try {
      const res = await api.guestRegister({
        ...form,
        wedding_code: form.wedding_code.trim().toUpperCase(),
        invitation_id: form.invitation_id.trim().toUpperCase(),
        attending_count: Number(form.attending_count),
        family_count: Number(form.family_count),
        wheelchair_count: form.has_wheelchair ? Number(form.wheelchair_count) : 0,
        assistance_count: form.has_wheelchair ? Number(form.assistance_count) : 0,
      });
      setSession({
        role: "guest",
        authProvider: res.auth_provider,
        user: res.guest,
        wedding: res.wedding,
        idToken: res.tokens.id_token,
        accessToken: res.tokens.access_token,
      });
      let qrUrl = "";
      try {
        qrUrl = await fetchAuthorizedBlobUrl(`/api/guests/${res.guest.id}/qr`);
      } catch { /* fallback */ }
      setDone({ guest: res.guest, wedding: res.wedding, qrUrl });
      showToast("Registration confirmed! Save your entrance QR pass.");
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Registration failed.");
    } finally {
      setBusy(false);
    }
  };

  if (done) {
    return (
      <>
        <Navbar />
        <div className="auth-shell">
          <div className="auth-card text-center">
            <span className="eyebrow">Registration Confirmed</span>
            <h1 className="mt-2">Welcome, {done.guest.full_name}!</h1>
            <p className="text-muted text-sm mt-1">
              Registration ID: <strong>{done.guest.registration_id}</strong> &middot; {done.guest.attending_count} attendee(s)
            </p>
            <div className="qr-frame mt-3">
              {done.qrUrl ? (
                <img src={done.qrUrl} alt="Entrance QR pass" width={230} height={230} />
              ) : (
                <div className="text-xs text-muted">Open Guest Portal to view your QR code.</div>
              )}
            </div>
            <div className="flex gap-2 flex-wrap mt-3" style={{ justifyContent: "center" }}>
              <button
                className="btn btn-primary"
                onClick={() => downloadAuthorizedFile(`/api/guests/${done.guest.id}/qr?download=1`, `wedwise-qr-${done.guest.registration_id}.svg`)}
              >
                Download QR Code (SVG)
              </button>
              <Link className="btn btn-outline" to="/guest/dashboard">Go to Guest Portal</Link>
            </div>
          </div>
        </div>
      </>
    );
  }

  return (
    <>
      <Navbar />
      <div className="auth-shell">
        <div className="auth-card wide">
          <div className="auth-header">
            <span className="eyebrow">Guest Registration</span>
            <h1>RSVP &amp; Receive Your Entrance QR Code</h1>
            <p>Enter the organiser's unique Wedding Code to confirm attendance and accessibility needs.</p>
          </div>
          {err && <div className="alert alert-error">{err}</div>}
          <form onSubmit={onSubmit}>
            <div className="form-group">
              <label className="form-label">Organiser's Unique Wedding Code</label>
              <div className="input-inline">
                <input className="form-input" required value={form.wedding_code} onChange={(e) => set("wedding_code", e.target.value)} style={{ textTransform: "uppercase" }} placeholder="e.g. WED-2026-A82K9" />
                <button type="button" className="btn btn-outline" onClick={verifyCode}>Verify</button>
              </div>
              {codeCheck && (
                <div className={`alert ${codeCheck.ok ? "alert-success" : "alert-error"} text-xs mt-1`} style={{ marginBottom: 0 }}>
                  {codeCheck.msg}
                </div>
              )}
            </div>
            <div className="form-row-3">
              <div className="form-group"><label className="form-label">Full Name</label><input className="form-input" required value={form.full_name} onChange={(e) => set("full_name", e.target.value)} /></div>
              <div className="form-group"><label className="form-label">Invitation ID</label><input className="form-input" required value={form.invitation_id} onChange={(e) => set("invitation_id", e.target.value)} style={{ textTransform: "uppercase" }} placeholder="INV-205" /></div>
              <div className="form-group"><label className="form-label">Mobile Number</label><input className="form-input" required value={form.phone} onChange={(e) => set("phone", e.target.value)} /></div>
            </div>
            <div className="form-row-3">
              <div className="form-group"><label className="form-label">Create Password</label><input className="form-input" type="password" required value={form.password} onChange={(e) => set("password", e.target.value)} placeholder="Min. 8 chars & 1 number" /></div>
              <div className="form-group"><label className="form-label">People Attending</label><input className="form-input" type="number" min={1} max={20} value={form.attending_count} onChange={(e) => set("attending_count", e.target.value)} /></div>
              <div className="form-group"><label className="form-label">Family Members</label><input className="form-input" type="number" min={0} max={19} value={form.family_count} onChange={(e) => set("family_count", e.target.value)} /></div>
            </div>
            <div className="form-group">
              <label className="form-label">Any wheelchair-dependent or physically challenged guests attending?</label>
              <div className="flex gap-3 mt-1">
                <label className="flex items-center gap-1" style={{ cursor: "pointer" }}><input type="radio" checked={!form.has_wheelchair} onChange={() => set("has_wheelchair", false)} /> No</label>
                <label className="flex items-center gap-1" style={{ cursor: "pointer" }}><input type="radio" checked={form.has_wheelchair} onChange={() => set("has_wheelchair", true)} /> Yes — show details</label>
              </div>
            </div>
            {form.has_wheelchair && (
              <div className="conditional-panel">
                <div className="form-row">
                  <div className="form-group"><label className="form-label">Wheelchair Users</label><input className="form-input" type="number" min={1} max={10} value={form.wheelchair_count} onChange={(e) => set("wheelchair_count", e.target.value)} /></div>
                  <div className="form-group"><label className="form-label">Assistance Needed</label><input className="form-input" type="number" min={0} max={10} value={form.assistance_count} onChange={(e) => set("assistance_count", e.target.value)} /></div>
                </div>
                <div className="form-row">
                  <div className="form-group" style={{ marginBottom: 0 }}><label className="form-label">Names of Guests</label><input className="form-input" value={form.accessible_guest_names} onChange={(e) => set("accessible_guest_names", e.target.value)} /></div>
                  <div className="form-group" style={{ marginBottom: 0 }}><label className="form-label">Accessibility Notes</label><input className="form-input" value={form.accessibility_notes} onChange={(e) => set("accessibility_notes", e.target.value)} /></div>
                </div>
              </div>
            )}
            <div className="form-row-3">
              <div className="form-group">
                <label className="form-label">Food Preference</label>
                <select className="form-select" value={form.food_preference} onChange={(e) => set("food_preference", e.target.value)}>
                  <option>Vegetarian</option><option>Non-Vegetarian</option><option>Jain Vegetarian</option><option>Vegan</option>
                </select>
              </div>
              <div className="form-group"><label className="form-label">Family / Group Name</label><input className="form-input" value={form.group_name} onChange={(e) => set("group_name", e.target.value)} /></div>
              <div className="form-group"><label className="form-label">Seating Preference</label><input className="form-input" value={form.family_seating_pref} onChange={(e) => set("family_seating_pref", e.target.value)} /></div>
            </div>
            <button className="btn btn-primary btn-block" disabled={busy} type="submit">
              {busy ? "Registering..." : "Complete Registration & Generate QR Pass"}
            </button>
          </form>
        </div>
      </div>
    </>
  );
};
