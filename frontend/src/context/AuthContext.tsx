import React, { createContext, useContext, useEffect, useState } from 'react';
import { api, getGuestToken, getOrganiserToken, setGuestToken, setOrganiserToken } from '../api/client';
import type { OrganiserInfo, WeddingPublic } from '../types';

interface AuthContextValue {
  loading: boolean;
  organiser: OrganiserInfo | null;
  wedding: WeddingPublic | null;
  guestActive: boolean;
  loginOrganiserSession: (token: string, org: OrganiserInfo, wed: WeddingPublic) => void;
  logoutOrganiser: () => void;
  loginGuestSession: (token: string) => void;
  logoutGuest: () => void;
  refreshWedding: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue>({
  loading: true,
  organiser: null,
  wedding: null,
  guestActive: false,
  loginOrganiserSession: () => {},
  logoutOrganiser: () => {},
  loginGuestSession: () => {},
  logoutGuest: () => {},
  refreshWedding: async () => {},
});

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [loading, setLoading] = useState(true);
  const [organiser, setOrganiser] = useState<OrganiserInfo | null>(null);
  const [wedding, setWedding] = useState<WeddingPublic | null>(null);
  const [guestActive, setGuestActive] = useState(Boolean(getGuestToken()));

  useEffect(() => {
    const boot = async () => {
      if (getOrganiserToken()) {
        try {
          const data = await api.organiserMe();
          setOrganiser(data.organiser);
          setWedding(data.wedding);
        } catch {
          setOrganiserToken(null);
          setOrganiser(null);
          setWedding(null);
        }
      }
      setGuestActive(Boolean(getGuestToken()));
      setLoading(false);
    };
    boot();
  }, []);

  const loginOrganiserSession = (token: string, org: OrganiserInfo, wed: WeddingPublic) => {
    setOrganiserToken(token);
    setOrganiser(org);
    setWedding(wed);
  };

  const logoutOrganiser = () => {
    setOrganiserToken(null);
    setOrganiser(null);
    setWedding(null);
  };

  const loginGuestSession = (token: string) => {
    setGuestToken(token);
    setGuestActive(true);
  };

  const logoutGuest = () => {
    setGuestToken(null);
    setGuestActive(false);
  };

  const refreshWedding = async () => {
    if (!getOrganiserToken()) return;
    try {
      const data = await api.organiserMe();
      setWedding(data.wedding);
    } catch {
      // ignore
    }
  };

  return (
    <AuthContext.Provider
      value={{
        loading,
        organiser,
        wedding,
        guestActive,
        loginOrganiserSession,
        logoutOrganiser,
        loginGuestSession,
        logoutGuest,
        refreshWedding,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
