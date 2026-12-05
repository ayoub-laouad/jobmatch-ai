import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";

import { api, tokenStore } from "@/api/client";
import type { TokenOut, User } from "@/api/types";

interface AuthState {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, fullName: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(Boolean(tokenStore.get()));

  useEffect(() => {
    if (!tokenStore.get()) return;
    api<User>("/auth/me")
      .then(setUser)
      .catch(() => tokenStore.clear())
      .finally(() => setLoading(false));
  }, []);

  const accept = (out: TokenOut) => {
    tokenStore.set(out.access_token);
    setUser(out.user);
  };

  const login = useCallback(async (email: string, password: string) => {
    accept(await api<TokenOut>("/auth/login", { method: "POST", json: { email, password } }));
  }, []);

  const register = useCallback(async (email: string, password: string, full_name: string) => {
    accept(await api<TokenOut>("/auth/register", { method: "POST", json: { email, password, full_name } }));
  }, []);

  const logout = useCallback(() => {
    tokenStore.clear();
    setUser(null);
  }, []);

  return <AuthContext.Provider value={{ user, loading, login, register, logout }}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth doit être utilisé dans <AuthProvider>");
  return ctx;
}
