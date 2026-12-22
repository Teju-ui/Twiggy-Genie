import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api, getStoredToken, setStoredToken } from "../services/api";
import type { DietType, UserProfile } from "../types/api";

interface AuthContextValue {
  token: string | null;
  profile: UserProfile | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (payload: {
    email: string;
    password: string;
    full_name: string;
    diet: DietType;
    allergens: string[];
    default_budget: number;
    preferred_city: string;
  }) => Promise<void>;
  logout: () => void;
  refreshProfile: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(() => getStoredToken());
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [loading, setLoading] = useState<boolean>(() => Boolean(getStoredToken()));

  const logout = useCallback(() => {
    setStoredToken(null);
    setToken(null);
    setProfile(null);
  }, []);

  const refreshProfile = useCallback(async () => {
    if (!getStoredToken()) {
      setProfile(null);
      setLoading(false);
      return;
    }
    try {
      const p = await api.getProfile();
      setProfile(p);
    } catch {
      logout();
    } finally {
      setLoading(false);
    }
  }, [logout]);

  useEffect(() => {
    refreshProfile();
  }, [refreshProfile]);

  const login = async (email: string, password: string) => {
    const res = await api.login({ email, password });
    setStoredToken(res.access_token);
    setToken(res.access_token);
    const p = await api.getProfile();
    setProfile(p);
  };

  const register = async (payload: {
    email: string;
    password: string;
    full_name: string;
    diet: DietType;
    allergens: string[];
    default_budget: number;
    preferred_city: string;
  }) => {
    const res = await api.register(payload);
    setStoredToken(res.access_token);
    setToken(res.access_token);
    const p = await api.getProfile();
    setProfile(p);
  };

  return (
    <AuthContext.Provider value={{ token, profile, loading, login, register, logout, refreshProfile }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
