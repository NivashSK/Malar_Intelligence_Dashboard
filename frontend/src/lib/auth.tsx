"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { apiFetch, setCsrfToken } from "./api";

export interface AuthUser {
  id: number;
  username: string;
  email: string;
  full_name: string;
  role_code: string;
  role_name: string;
  all_branches: boolean;
  must_change_password: boolean;
  last_login_at: string | null;
}

export interface BranchOption {
  code: string;
  name: string;
  division_group: string;
}

interface AuthResponse {
  user: AuthUser;
  permissions: string[];
  branches: BranchOption[];
  csrf_token: string;
  inactivity_timeout_minutes: number;
}

interface AuthContextValue {
  user: AuthUser | null;
  permissions: string[];
  branches: BranchOption[];
  inactivityMinutes: number;
  loading: boolean;
  hasPermission: (perm: string) => boolean;
  refresh: () => Promise<void>;
  login: (identifier: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [permissions, setPermissions] = useState<string[]>([]);
  const [branches, setBranches] = useState<BranchOption[]>([]);
  const [inactivityMinutes, setInactivityMinutes] = useState<number>(30);
  const [loading, setLoading] = useState<boolean>(true);

  const applyAuth = useCallback((data: AuthResponse) => {
    setUser(data.user);
    setPermissions(data.permissions);
    setBranches(data.branches);
    setInactivityMinutes(data.inactivity_timeout_minutes || 30);
    setCsrfToken(data.csrf_token);
  }, []);

  const clearAuth = useCallback(() => {
    setUser(null);
    setPermissions([]);
    setBranches([]);
    setCsrfToken(null);
  }, []);

  const refresh = useCallback(async () => {
    try {
      const data = await apiFetch<AuthResponse>("/api/auth/me");
      applyAuth(data);
    } catch {
      clearAuth();
    } finally {
      setLoading(false);
    }
  }, [applyAuth, clearAuth]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const login = useCallback(
    async (identifier: string, password: string) => {
      const data = await apiFetch<AuthResponse>("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({ identifier, password }),
      });
      applyAuth(data);
    },
    [applyAuth]
  );

  const logout = useCallback(async () => {
    try {
      await apiFetch("/api/auth/logout", { method: "POST" });
    } catch {
      // ignore
    }
    clearAuth();
  }, [clearAuth]);

  const hasPermission = useCallback(
    (perm: string) => {
      if (!user) return false;
      if (user.role_code === "SUPER_ADMIN") return true;
      return permissions.includes(perm);
    },
    [user, permissions]
  );

  return (
    <AuthContext.Provider
      value={{ user, permissions, branches, inactivityMinutes, loading, hasPermission, refresh, login, logout }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
