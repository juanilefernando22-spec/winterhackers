import React, { useEffect } from "react";
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { GiftsPage } from "./pages/GiftsPage";
import { GuestDashboardPage } from "./pages/GuestPages";
import {
  AIAllocationPage,
  AnnouncementsPage,
  CheckInPage,
  DamageAlertsPage,
  EmergencyPage,
  GuestManagementPage,
  MarriageDetailsPage,
  ReceptionOverviewPage,
  SeatingMapPage,
} from "./pages/OrganiserPages";
import {
  GuestLoginPage,
  GuestRegisterPage,
  LandingPage,
  OrganiserLoginPage,
  OrganiserRegisterPage,
} from "./pages/PublicPages";
import type { Role } from "./types";

const RequireAuth: React.FC<{ role?: Role; children: React.ReactElement }> = ({ role, children }) => {
  const { loading, authenticated, role: userRole } = useAuth();
  if (loading) return <div className="loading-box"><span className="spinner" /> Loading WedWise AI...</div>;
  if (!authenticated) return <Navigate to={role === "organiser" ? "/organiser/login" : "/guest/login"} replace />;
  if (role && userRole !== role) {
    return <Navigate to={userRole === "organiser" ? "/reception/overview" : "/guest/dashboard"} replace />;
  }
  return children;
};

const SceneWatcher: React.FC = () => {
  const loc = useLocation();
  useEffect(() => {
    document.body.classList.toggle("scene-home", loc.pathname === "/");
  }, [loc.pathname]);
  return null;
};

export const App: React.FC = () => (
  <AuthProvider>
    <BrowserRouter>
      <SceneWatcher />
      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="/organiser/login" element={<OrganiserLoginPage />} />
        <Route path="/organiser/register" element={<OrganiserRegisterPage />} />
        <Route path="/guest/login" element={<GuestLoginPage />} />
        <Route path="/guest/register" element={<GuestRegisterPage />} />

        <Route path="/guest/dashboard" element={<RequireAuth role="guest"><GuestDashboardPage /></RequireAuth>} />
        <Route path="/gifts" element={<RequireAuth><GiftsPage /></RequireAuth>} />

        <Route path="/reception/overview" element={<RequireAuth role="organiser"><ReceptionOverviewPage /></RequireAuth>} />
        <Route path="/reception/guests" element={<RequireAuth role="organiser"><GuestManagementPage /></RequireAuth>} />
        <Route path="/reception/checkin" element={<RequireAuth role="organiser"><CheckInPage /></RequireAuth>} />
        <Route path="/reception/allocate" element={<RequireAuth role="organiser"><AIAllocationPage /></RequireAuth>} />
        <Route path="/reception/map" element={<RequireAuth role="organiser"><SeatingMapPage eventType="reception" /></RequireAuth>} />
        <Route path="/reception/emergency" element={<RequireAuth role="organiser"><EmergencyPage /></RequireAuth>} />
        <Route path="/reception/damage" element={<RequireAuth role="organiser"><DamageAlertsPage /></RequireAuth>} />

        <Route path="/marriage/details" element={<RequireAuth role="organiser"><MarriageDetailsPage /></RequireAuth>} />
        <Route path="/marriage/map" element={<RequireAuth role="organiser"><SeatingMapPage eventType="marriage" /></RequireAuth>} />
        <Route path="/marriage/announcements" element={<RequireAuth role="organiser"><AnnouncementsPage /></RequireAuth>} />

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  </AuthProvider>
);

export default App;
