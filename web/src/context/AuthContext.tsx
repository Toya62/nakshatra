"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import type { AuthUser, UsageStatus } from "@/lib/authHelpers";
import {
  fetchAuthMe,
  loginUser,
  loginWithGoogle,
  registerUser,
  setAuthToken,
} from "@/lib/api";

interface TenantInfo {
  tenant_id: string;
  display_name: string;
}

interface AuthContextValue {
  user: AuthUser | null;
  usage: UsageStatus | null;
  tenant: TenantInfo;
  loading: boolean;
  authModalOpen: boolean;
  pricingModalOpen: boolean;
  openAuthModal: () => void;
  closeAuthModal: () => void;
  openPricingModal: () => void;
  closePricingModal: () => void;
  refreshAuth: () => Promise<void>;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, name?: string) => Promise<void>;
  loginGoogle: (idToken: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [usage, setUsage] = useState<UsageStatus | null>(null);
  const [tenant, setTenant] = useState<TenantInfo>({
    tenant_id: "default",
    display_name: "Nakshatra",
  });
  const [loading, setLoading] = useState(true);
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [pricingModalOpen, setPricingModalOpen] = useState(false);

  const refreshAuth = useCallback(async () => {
    try {
      const data = await fetchAuthMe();
      setUser(data.user);
      setUsage(data.usage);
      if (data.tenant) setTenant(data.tenant);
    } catch {
      // Backend might be starting; keep defaults gracefully
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshAuth();
  }, [refreshAuth]);

  const login = useCallback(async (email: string, password: string) => {
    const res = await loginUser(email, password);
    setAuthToken(res.access_token);
    setUser(res.user);
    setUsage(res.usage);
    setAuthModalOpen(false);
  }, []);

  const register = useCallback(async (email: string, password: string, name = "") => {
    const res = await registerUser(email, password, name);
    setAuthToken(res.access_token);
    setUser(res.user);
    setUsage(res.usage);
    setAuthModalOpen(false);
  }, []);

  const loginGoogle = useCallback(async (idToken: string) => {
    const res = await loginWithGoogle(idToken);
    setAuthToken(res.access_token);
    setUser(res.user);
    setUsage(res.usage);
    setAuthModalOpen(false);
  }, []);

  const logout = useCallback(() => {
    setAuthToken(null);
    setUser(null);
    refreshAuth();
  }, [refreshAuth]);

  return (
    <AuthContext.Provider
      value={{
        user,
        usage,
        tenant,
        loading,
        authModalOpen,
        pricingModalOpen,
        openAuthModal: () => setAuthModalOpen(true),
        closeAuthModal: () => setAuthModalOpen(false),
        openPricingModal: () => setPricingModalOpen(true),
        closePricingModal: () => setPricingModalOpen(false),
        refreshAuth,
        login,
        register,
        loginGoogle,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within AuthProvider");
  }
  return ctx;
}
