import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, getStoredToken, setStoredTokens } from "../services/api";
import type { GuestRecord, HealthResponse, OrganiserUser, Role, Wedding } from "../types";

interface AuthState {
  loading: boolean;
  authenticated: boolean;
  role: Role | null;
  authProvider: string | null;
  user: OrganiserUser | GuestRecord | null;
  wedding: Wedding | null;
  weddings: Wedding[];
  health: HealthResponse | null;
  toast: { msg: string; type: "success" | "error" } | null;
  showToast: (msg: string, type?: "success" | "error") => void;
  setSession: (data: {
    role: Role;
    authProvider: string;
    user: OrganiserUser | GuestRecord;
    wedding: Wedding | null;
    weddings?: Wedding[];
    idToken: string;
    accessToken?: string;
  }) => void;
  setActiveWedding: (w: Wedding) => void;
  refreshMe: () => Promise<void>;
  signOut: () => Promise<void>;
}

const AuthContext = createContext<AuthState | null>(null);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [loading, setLoading] = useState(true);
  const [authenticated, setAuthenticated] = useState(false);
  const [role, setRole] = useState<Role | null>(null);
  const [authProvider, setAuthProvider] = useState<string | null>(null);
  const [user, setUser] = useState<OrganiserUser | GuestRecord | null>(null);
  const [wedding, setWedding] = useState<Wedding | null>(null);
  const [weddings, setWeddings] = useState<Wedding[]>([]);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [toast, setToast] = useState<{ msg: string; type: "success" | "error" } | null>(null);

  const showToast = useCallback((msg: string, type: "success" | "error" = "success") => {
    setToast({ msg, type });
    window.setTimeout(() => setToast(null), 3600);
  }, []);

  const refreshMe = useCallback(async () => {
    try {
      const h = await api.health();
      setHealth(h);
    } catch {
      setHealth(null);
    }
    const token = getStoredToken();
    if (!token) {
      setAuthenticated(false);
      setRole(null);
      setUser(null);
      setWedding(null);
      setWeddings([]);
      setLoading(false);
      return;
    }
    try {
      const me = await api.me();
      setAuthenticated(Boolean(me.authenticated));
      setRole(me.role);
      setAuthProvider(me.auth_provider);
      setUser(me.user);
      setWedding(me.wedding);
      setWeddings(me.weddings || (me.wedding ? [me.wedding] : []));
    } catch {
      setStoredTokens(null, null);
      setAuthenticated(false);
      setRole(null);
      setUser(null);
      setWedding(null);
      setWeddings([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshMe();
  }, [refreshMe]);

  const setSession: AuthState["setSession"] = (data) => {
    setStoredTokens(data.idToken, data.accessToken || null);
    setAuthenticated(true);
    setRole(data.role);
    setAuthProvider(data.authProvider);
    setUser(data.user);
    setWedding(data.wedding);
    setWeddings(data.weddings || (data.wedding ? [data.wedding] : []));
  };

  const signOut = async () => {
    try {
      await api.logout();
    } catch {
      /* ignore network error during sign-out */
    }
    setStoredTokens(null, null);
    setAuthenticated(false);
    setRole(null);
    setAuthProvider(null);
    setUser(null);
    setWedding(null);
    setWeddings([]);
    showToast("Signed out safely.");
  };

  return (
    <AuthContext.Provider
      value={{
        loading,
        authenticated,
        role,
        authProvider,
        user,
        wedding,
        weddings,
        health,
        toast,
        showToast,
        setSession,
        setActiveWedding: (w) => {
          setWedding(w);
          setWeddings((prev) => (prev.some((x) => x.id === w.id) ? prev.map((x) => (x.id === w.id ? w : x)) : [w, ...prev]));
        },
        refreshMe,
        signOut,
      }}
    >
      {children}
      {toast && (
        <div id="toast-root" aria-live="polite" aria-atomic="true">
          <div className={`toast ${toast.type === "error" ? "toast-error" : "toast-success"}`}>
            {toast.msg}
          </div>
        </div>
      )}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
