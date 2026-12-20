import React from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export function fmtDate(str?: string | null): string {
  if (!str) return "—";
  const d = new Date(str.length === 10 ? `${str}T00:00:00` : str);
  if (Number.isNaN(d.getTime())) return str;
  return d.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
}

export function StatusBadge({ status }: { status: string }) {
  const map: Record<string, string> = {
    Arrived: "badge-green",
    Available: "badge-green",
    Registered: "badge-gold",
    Occupied: "badge-grey",
    Damaged: "badge-red",
    "Under Maintenance": "badge-red",
    Unavailable: "badge-red",
    Cancelled: "badge-red",
    Pending: "badge-gold",
    Approved: "badge-green",
    Rejected: "badge-red",
    Open: "badge-red",
    Resolved: "badge-green",
  };
  return <span className={`badge ${map[status] || "badge-gold"}`}>{status}</span>;
}

export const Navbar: React.FC = () => {
  const { authenticated, role, wedding, weddings, setActiveWedding, signOut, authProvider } = useAuth();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await signOut();
    navigate("/");
  };

  return (
    <header className="navbar">
      <div className="container navbar-inner">
        <Link to="/" className="brand">
          <span className="brand-mark">
            <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <circle cx="9" cy="12" r="5" />
              <circle cx="15" cy="12" r="5" />
            </svg>
          </span>
          <span>
            WedWise <span className="gold">AI</span>
          </span>
        </Link>
        <nav className="nav-links" aria-label="Main navigation">
          {authenticated ? (
            role === "organiser" ? (
              <>
                <span className={`badge ${authProvider === "cognito" ? "badge-green" : "badge-gold"}`} style={{ fontSize: "0.7rem" }}>
                  {authProvider === "cognito" ? "Cognito" : "Dev Auth"}
                </span>
                {weddings.length > 1 ? (
                  <select
                    className="form-select"
                    style={{ width: "auto", padding: "0.3rem 0.6rem", fontSize: "0.8rem" }}
                    value={wedding?.id || ""}
                    onChange={(e) => {
                      const picked = weddings.find((w) => w.id === Number(e.target.value));
                      if (picked) setActiveWedding(picked);
                    }}
                  >
                    {weddings.map((w) => (
                      <option key={w.id} value={w.id}>
                        {w.couple_names} ({w.wedding_code})
                      </option>
                    ))}
                  </select>
                ) : (
                  wedding && <span className="wedding-code-pill text-xs">{wedding.wedding_code}</span>
                )}
                <Link className="nav-link" to="/reception/overview">
                  {wedding?.couple_names || "Dashboard"}
                </Link>
                <button className="btn btn-outline btn-sm" onClick={handleLogout}>
                  Sign Out
                </button>
              </>
            ) : (
              <>
                <Link className="nav-link" to="/guest/dashboard">
                  My Pass &amp; Table
                </Link>
                <Link className="nav-link" to="/gifts">
                  Gift Ideas
                </Link>
                <button className="btn btn-outline btn-sm" onClick={handleLogout}>
                  Sign Out
                </button>
              </>
            )
          ) : (
            <>
              <Link className="nav-link" to="/">
                Home
              </Link>
              <Link className="nav-link" to="/guest/login">
                Guest Portal
              </Link>
              <Link className="btn btn-primary btn-sm" to="/organiser/login">
                Organiser Login
              </Link>
            </>
          )}
        </nav>
      </div>
    </header>
  );
};

export const AppShell: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { role } = useAuth();
  return (
    <>
      <Navbar />
      <div className="dash-layout">
        <aside className="sidebar" aria-label="Wedding Management Sections">
          {role === "organiser" ? (
            <>
              <div className="sidebar-section">
                <div className="sidebar-section-title">
                  <span>1. Reception</span>
                </div>
                <NavLink className="sidebar-link" to="/reception/overview">
                  Reception Overview
                </NavLink>
                <NavLink className="sidebar-link" to="/reception/guests">
                  Guest Registrations
                </NavLink>
                <NavLink className="sidebar-link" to="/reception/checkin">
                  QR Check-In
                </NavLink>
                <NavLink className="sidebar-link" to="/reception/allocate">
                  AI Seating Engine
                </NavLink>
                <NavLink className="sidebar-link" to="/reception/map">
                  Seating Chart &amp; Tables
                </NavLink>
                <NavLink className="sidebar-link" to="/reception/emergency">
                  Overflow &amp; Emergency
                </NavLink>
                <NavLink className="sidebar-link" to="/reception/damage">
                  Table Damage Alerts
                </NavLink>
              </div>
              <div className="sidebar-section">
                <div className="sidebar-section-title">
                  <span>2. Marriage</span>
                </div>
                <NavLink className="sidebar-link" to="/marriage/details">
                  Marriage Details
                </NavLink>
                <NavLink className="sidebar-link" to="/marriage/map">
                  Marriage Seating Chart
                </NavLink>
                <NavLink className="sidebar-link" to="/marriage/announcements">
                  Announcements
                </NavLink>
              </div>
              <div className="sidebar-section">
                <div className="sidebar-section-title">
                  <span>3. Gift Ideas</span>
                </div>
                <NavLink className="sidebar-link" to="/gifts">
                  Gift Preferences
                </NavLink>
              </div>
            </>
          ) : (
            <>
              <div className="sidebar-section">
                <div className="sidebar-section-title">
                  <span>1. Reception</span>
                </div>
                <NavLink className="sidebar-link" to="/guest/dashboard">
                  My QR Pass &amp; Table
                </NavLink>
              </div>
              <div className="sidebar-section">
                <div className="sidebar-section-title">
                  <span>2. Marriage</span>
                </div>
                <Link className="sidebar-link" to="/guest/dashboard#marriage">
                  Ceremony &amp; Venue
                </Link>
              </div>
              <div className="sidebar-section">
                <div className="sidebar-section-title">
                  <span>3. Gift Ideas</span>
                </div>
                <NavLink className="sidebar-link" to="/gifts">
                  Optional Gift List
                </NavLink>
              </div>
            </>
          )}
        </aside>
        <main className="dash-main">{children}</main>
      </div>
    </>
  );
};

export const DonutChart: React.FC<{
  segments: Array<{ color: string; value: number }>;
  centerValue: string;
  centerLabel: string;
}> = ({ segments, centerValue, centerLabel }) => {
  const total = segments.reduce((a, s) => a + s.value, 0);
  if (!total) {
    return (
      <div className="donut-ring" style={{ background: "#EFE8DC" }}>
        <div className="donut-hole">
          <strong style={{ fontFamily: "var(--font-serif)", fontSize: "1.25rem" }}>0%</strong>
          <span className="text-xs text-muted">{centerLabel}</span>
        </div>
      </div>
    );
  }
  let acc = 0;
  const stops = segments
    .filter((s) => s.value > 0)
    .map((s) => {
      const start = acc;
      acc += (s.value / total) * 100;
      return `${s.color} ${start.toFixed(1)}% ${acc.toFixed(1)}%`;
    })
    .join(", ");
  return (
    <div className="donut-ring" style={{ background: `conic-gradient(${stops})` }} role="img" aria-label={centerLabel}>
      <div className="donut-hole">
        <strong style={{ fontFamily: "var(--font-serif)", fontSize: "1.28rem", color: "var(--charcoal)" }}>
          {centerValue}
        </strong>
        <span className="text-xs text-muted">{centerLabel}</span>
      </div>
    </div>
  );
};
