"use client";

import React from "react";
import { Activity, Crown, LogIn, LogOut, Menu, User, X } from "lucide-react";
import { ThemeToggle } from "@/components/ThemeToggle";
import { LanguageToggle } from "@/components/LanguageToggle";
import { NakshatraLogo } from "@/components/NakshatraLogo";
import { useLanguage } from "@/context/LanguageContext";
import { useAuth } from "@/context/AuthContext";

// Re-export TabId from Sidebar so existing imports still work
export type { TabId } from "@/components/Sidebar";

interface Props {
  apiStatus: "connected" | "offline" | "checking";
  mobileMenuOpen: boolean;
  onToggleMobile: () => void;
  onToggleSlim?: () => void;
  sidebarSlim?: boolean;
}

export const Navbar: React.FC<Props> = ({
  apiStatus,
  mobileMenuOpen,
  onToggleMobile,
}) => {
  const { t, lang } = useLanguage();
  const isNe = lang === "ne";
  const { user, tenant, openAuthModal, openPricingModal, logout } = useAuth();

  return (
    <header
      className="app-header"
      style={{
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        padding: "0 var(--space-6)",
        background: "var(--bg-base)",
        borderBottom: "1px solid var(--border-subtle)",
        position: "sticky",
        top: 0,
        zIndex: 100,
        gap: "var(--space-3)",
      }}
    >
      {/* Left — Brand & Logo (preceded by hamburger toggle on mobile only) */}
      <div style={{ display: "flex", alignItems: "center", gap: "var(--space-3)" }}>
        {/* Mobile drawer toggle — hidden on desktop (>768px), visible on mobile */}
        <button
          type="button"
          onClick={onToggleMobile}
          aria-label={mobileMenuOpen ? "Close navigation menu" : "Open navigation menu"}
          aria-expanded={mobileMenuOpen}
          aria-controls="app-sidebar"
          title={mobileMenuOpen ? "Close navigation" : "Open navigation"}
          className="btn-icon hamburger-btn mobile-only"
          style={{
            background: "var(--bg-subtle)",
            border: "1px solid var(--border-subtle)",
            color: "var(--text-high)",
            cursor: "pointer",
            width: "36px",
            height: "36px",
            borderRadius: "var(--radius-md)",
            alignItems: "center",
            justifyContent: "center",
            transition: "all 0.18s ease",
            flexShrink: 0,
          }}
          onMouseEnter={(e) => {
            e.currentTarget.style.borderColor = "var(--gold-border)";
            e.currentTarget.style.color = "var(--gold-vivid)";
            e.currentTarget.style.background = "var(--bg-input)";
          }}
          onMouseLeave={(e) => {
            e.currentTarget.style.borderColor = "var(--border-subtle)";
            e.currentTarget.style.color = "var(--text-high)";
            e.currentTarget.style.background = "var(--bg-subtle)";
          }}
        >
          {mobileMenuOpen
            ? <X size={18} aria-hidden="true" />
            : <Menu size={18} aria-hidden="true" />}
        </button>

        {/* Sacred Vedic Vector Emblem */}
        <NakshatraLogo size={38} />

        <div>
          <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
            <h1
              className="serif-display gold-gradient-text"
              style={{ fontSize: "1.32rem", fontWeight: 700, lineHeight: 1, letterSpacing: "0.11em" }}
            >
              {tenant.tenant_id !== "default" ? tenant.display_name.toUpperCase() : "NAKSHATRA"}
            </h1>
            {tenant.tenant_id !== "default" && (
              <span className="badge badge-gold" style={{ fontSize: "10px", padding: "2px 6px" }}>
                {tenant.tenant_id}
              </span>
            )}
          </div>
          <p
            className="navbar-tagline"
            style={{
              fontSize: "12px",
              fontWeight: 600,
              color: "var(--text-low)",
              letterSpacing: "0.1em",
              marginTop: "3px",
              textTransform: "uppercase",
            }}
          >
            {t.common.tagline}
          </p>
        </div>
      </div>

      {/* Right — Language Switch + Theme + Auth + Go Pro */}
      <div style={{ display: "flex", alignItems: "center", gap: "6px", flexShrink: 0 }}>
        <LanguageToggle />
        <ThemeToggle />
        <div style={{ width: "1px", height: "18px", background: "var(--gold-border)", margin: "0 2px" }} aria-hidden="true" />
        {user ? (
          <>
            <button
              type="button"
              onClick={openPricingModal}
              className="native-btn"
              title="Subscription plan"
              style={{
                gap: "5px",
                borderColor: user.tier === "pro" ? "var(--gold-border)" : undefined,
                color: user.tier === "pro" ? "var(--gold-vivid)" : undefined,
              }}
            >
              <Crown size={13} color={user.tier === "pro" ? "var(--gold-vivid)" : "currentColor"} aria-hidden="true" />
              <span>{user.tier === "pro" ? (isNe ? "प्रो" : "Pro") : (isNe ? "प्रो लिनुहोस्" : "Go Pro")}</span>
            </button>
            <span
              className="native-btn"
              style={{ cursor: "default", maxWidth: "140px", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}
              title={user.email}
            >
              <User size={13} aria-hidden="true" />
              <span>{user.name || user.email.split("@")[0]}</span>
            </span>
            <button
              type="button"
              onClick={logout}
              className="native-btn"
              aria-label="Sign out"
              title="Sign out"
            >
              <LogOut size={13} aria-hidden="true" />
            </button>
          </>
        ) : (
          <>
            <button
              type="button"
              onClick={openAuthModal}
              className="native-btn"
            >
              <LogIn size={13} aria-hidden="true" />
              <span>{isNe ? "साइन इन" : "Sign In"}</span>
            </button>
            <button
              type="button"
              onClick={openPricingModal}
              className="btn-primary"
              style={{
                padding: "5px 12px",
                fontSize: "var(--type-micro)",
                fontWeight: 700,
                borderRadius: "999px",
                letterSpacing: "0.04em",
              }}
            >
              {isNe ? "प्रो" : "GO PRO"}
            </button>
          </>
        )}
        {apiStatus === "offline" && (
          <div
            className="badge badge-rose"
            style={{ gap: "5px", fontSize: "var(--type-micro)" }}
            title="Backend API offline"
          >
            <Activity size={11} aria-hidden="true" />
            <span className="badge-status-text">{t.common.offline}</span>
          </div>
        )}
      </div>
    </header>
  );
};
