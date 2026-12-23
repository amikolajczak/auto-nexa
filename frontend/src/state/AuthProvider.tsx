import React, { useMemo, useState } from "react";
import * as api from "../api/client";
import { AuthContext, type AuthCtx } from "./auth";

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

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
