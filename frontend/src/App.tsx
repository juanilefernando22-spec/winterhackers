import React, { useState } from 'react';
import { AuthProvider, useAuth } from './context/AuthContext';
import { LandingPage } from './pages/LandingPage';
import { OrganiserAuthPage } from './pages/OrganiserAuthPage';
import { GuestAuthPage } from './pages/GuestAuthPage';
import { GuestPortalPage } from './pages/GuestPortalPage';
import { OrganiserDashboard } from './pages/OrganiserDashboard';

type View = 'landing' | 'org-login' | 'org-register' | 'org-dashboard' | 'guest-auth' | 'guest-portal';

function AppRouter() {
  const { loading, organiser, guestActive } = useAuth();
  const [view, setView] = useState<View>('landing');

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#FAF7F2]">
        <div className="font-display text-3xl text-[#A47E3A]">WedWise AI</div>
      </div>
    );
  }

  if (view === 'org-dashboard' && organiser) {
    return <OrganiserDashboard onSignOut={() => setView('landing')} />;
  }

  if (view === 'guest-portal' && guestActive) {
    return <GuestPortalPage onExit={() => setView('landing')} />;
  }

  if (view === 'org-login') {
    return (
      <OrganiserAuthPage
        initialMode="login"
        onBack={() => setView('landing')}
        onSuccess={() => setView('org-dashboard')}
      />
    );
  }

  if (view === 'org-register') {
    return (
      <OrganiserAuthPage
        initialMode="register"
        onBack={() => setView('landing')}
        onSuccess={() => setView('org-dashboard')}
      />
    );
  }

  if (view === 'guest-auth') {
    return (
      <GuestAuthPage
        onBack={() => setView('landing')}
        onEnterPortal={() => setView('guest-portal')}
      />
    );
  }

  return (
    <LandingPage
      onOpenOrganiserLogin={() => setView(organiser ? 'org-dashboard' : 'org-login')}
      onOpenOrganiserSetup={() => setView('org-register')}
      onOpenGuestPortal={() => setView(guestActive ? 'guest-portal' : 'guest-auth')}
    />
  );
}

export default function App() {
  return (
    <AuthProvider>
      <AppRouter />
    </AuthProvider>
  );
}
