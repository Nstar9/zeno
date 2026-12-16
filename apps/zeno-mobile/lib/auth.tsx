import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';

import { zeno } from '@/lib/api';
import * as storage from '@/lib/storage';

export type User = {
  id: string;
  email: string;
  full_name?: string;
  avatar_url?: string;
  auth_provider?: string;
  subscription_status?: string;
  is_reviewer?: boolean;
  plan?: {
    tier?: 'free' | 'tax' | 'books';
    tier_name?: string;
    is_paid?: boolean;
    is_pilot?: boolean;
    pilot_ends_at?: string | null;
    currency?: string;
    currency_symbol?: string;
    price_monthly?: number;
    plan_note?: string;
    legacy_note?: string;
  };
  memberships?: { business_id: string; business: string; role: 'staff' | 'accountant' }[];
};

type AuthContextValue = {
  user: User | null;
  loading: boolean;
  isPro: boolean;
  signIn: (email: string, password: string) => Promise<void>;
  signUp: (email: string, password: string, fullName?: string) => Promise<void>;
  completeSession: (access: string, refresh?: string) => Promise<void>;
  signOut: () => Promise<void>;
  refreshUser: () => Promise<void>;
};

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  const refreshUser = useCallback(async () => {
    const token = await storage.getAccessToken();
    if (!token) {
      setUser(null);
      return;
    }
    const res = await zeno.auth.me();
    setUser(res.data.user ?? res.data);
  }, []);

  useEffect(() => {
    (async () => {
      const timeout = setTimeout(() => setLoading(false), 8000);
      try {
        await refreshUser();
      } catch {
        await storage.clearSession();
        setUser(null);
      } finally {
        clearTimeout(timeout);
        setLoading(false);
      }
    })();
  }, [refreshUser]);

  const completeSession = useCallback(
    async (access: string, refresh?: string) => {
      await storage.setTokens(access, refresh);
      await refreshUser();
    },
    [refreshUser]
  );

  const signIn = useCallback(
    async (email: string, password: string) => {
      const res = await zeno.auth.login(email, password);
      await completeSession(res.data.access_token, res.data.refresh_token);
    },
    [completeSession]
  );

  const signUp = useCallback(
    async (email: string, password: string, fullName?: string) => {
      const res = await zeno.auth.register({
        email,
        password,
        full_name: fullName || undefined,
      });
      await completeSession(res.data.access_token, res.data.refresh_token);
    },
    [completeSession]
  );

  const signOut = useCallback(async () => {
    await storage.clearSession();
    setUser(null);
  }, []);

  // Zeno Tax or better -- what used to be called Pro.
  const isPro = user?.plan?.is_paid === true || user?.subscription_status === 'active';

  const value = useMemo(
    () => ({
      user,
      loading,
      isPro,
      signIn,
      signUp,
      completeSession,
      signOut,
      refreshUser,
    }),
    [user, loading, isPro, signIn, signUp, completeSession, signOut, refreshUser]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}
