import React, { createContext, useContext, useMemo, useState } from "react";
import * as api from "../api/client";

type AuthCtx = {
  token: string | null;
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
};

const Ctx = createContext<AuthCtx | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem("ac_token"));

  const value = useMemo<AuthCtx>(
    () => ({
      token,
      async login(email, password) {
        const res = await api.login(email, password);
        localStorage.setItem("ac_token", res.access_token);
        setToken(res.access_token);
      },
      logout() {
        localStorage.removeItem("ac_token");
        setToken(null);
      },
    }),
    [token],
  );

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useAuth() {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("AuthProvider missing");
  return ctx;
}
