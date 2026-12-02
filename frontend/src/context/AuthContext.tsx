import { createContext, useContext, useMemo, useState, type ReactNode } from "react";
import { api } from "../lib/api";

export type User = {
  id: string;
  email: string;
  display_name: string;
  role: string;
  role_label: string;
  organization_code: string;
  status?: string;
};

type AuthValue = {
  token: string | null;
  user: User | null;
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
  can: (...roles: string[]) => boolean;
};

const AuthContext = createContext<AuthValue | null>(null);

function readUser(): User | null {
  const raw = localStorage.getItem("zein_user");
  if (!raw) return null;
  try {
    return JSON.parse(raw) as User;
  } catch {
    return null;
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem("zein_token"));
  const [user, setUser] = useState<User | null>(() => readUser());

  async function login(email: string, password: string) {
    const result = await api<{ access_token: string; user: User }>("/auth/login", {
      method: "POST",
      body: { email, password },
    });
    localStorage.setItem("zein_token", result.access_token);
    localStorage.setItem("zein_user", JSON.stringify(result.user));
    setToken(result.access_token);
    setUser(result.user);
  }

  function logout() {
    localStorage.removeItem("zein_token");
    localStorage.removeItem("zein_user");
    setToken(null);
    setUser(null);
  }

  const value = useMemo<AuthValue>(
    () => ({
      token,
      user,
      login,
      logout,
      can: (...roles: string[]) => Boolean(user && roles.includes(user.role)),
    }),
    [token, user]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthValue {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside AuthProvider");
  return context;
}
