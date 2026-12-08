"use client";

import React, { useEffect, useState } from "react";
import { Check, Crown, X } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { createCheckoutSession } from "@/lib/api";

export const PricingModal: React.FC = () => {
  const { pricingModalOpen, closePricingModal, user, openAuthModal } = useAuth();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!pricingModalOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") closePricingModal();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [pricingModalOpen, closePricingModal]);

  if (!pricingModalOpen) return null;

  const handleUpgrade = async () => {
    if (!user) {
      closePricingModal();
      openAuthModal();
      return;
    }
    setError(null);
    setLoading(true);
    try {
      const url = await createCheckoutSession();
      if (url) {
        window.location.href = url;
      }
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="pricing-modal-title"
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 300,
        background: "var(--bg-overlay)",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: "var(--space-4)",
      }}
      onClick={(e) => {
        if (e.target === e.currentTarget) closePricingModal();
      }}
    >
      <div
        className="card"
        style={{
          width: "100%",
          maxWidth: "880px",
          maxHeight: "90vh",
          overflowY: "auto",
          padding: "var(--space-6)",
          borderColor: "var(--border-card)",
          position: "relative",
          display: "flex",
          flexDirection: "column",
          gap: "var(--space-5)",
        }}
      >
        <button
          type="button"
          onClick={closePricingModal}
          aria-label="Close plans dialog"
          className="native-btn"
          style={{ position: "absolute", top: "14px", right: "14px", padding: "6px" }}
        >
          <X size={16} aria-hidden="true" />
        </button>

        <div>
          <h2 id="pricing-modal-title" style={{ fontFamily: "var(--font-serif)", fontSize: "var(--type-title)", color: "var(--text-high)" }}>
            Nakshatra Plans
          </h2>
          <p style={{ fontSize: "var(--type-small)", color: "var(--text-mid)", marginTop: "4px" }}>
            Core D1, Vimshottari MD/AD, Panchanga, and daily Rashifal are free with no sign-in required.
          </p>
        </div>

        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(230px, 1fr))", gap: "var(--space-4)" }}>
          {/* Plan 1: Guest */}
          <div className="card" style={{ padding: "var(--space-5)", display: "flex", flexDirection: "column", gap: "var(--space-3)" }}>
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "8px" }}>
              <div style={{ fontWeight: 700, fontSize: "var(--type-heading)", color: "var(--text-high)" }}>Guest</div>
              <span className="badge badge-cyan">No Sign-In</span>
            </div>
            <div style={{ fontSize: "1.6rem", fontWeight: 700, color: "var(--text-high)" }}>$0</div>
            <ul style={{ listStyle: "none", display: "flex", flexDirection: "column", gap: "8px", fontSize: "var(--type-small)", color: "var(--text-mid)" }}>
              <li style={{ display: "flex", gap: "8px", alignItems: "center" }}><Check size={14} color="var(--emerald)" /> Sample chart &amp; basic D1 + MD/AD</li>
              <li style={{ display: "flex", gap: "8px", alignItems: "center" }}><Check size={14} color="var(--emerald)" /> Daily Panchanga, Patro &amp; Rashifal</li>
              <li style={{ display: "flex", gap: "8px", alignItems: "center" }}><Check size={14} color="var(--emerald)" /> 2 AI consultations / day</li>
            </ul>
          </div>

          {/* Plan 2: Seeker (Free Account) */}
          <div className="card" style={{ padding: "var(--space-5)", display: "flex", flexDirection: "column", gap: "var(--space-3)" }}>
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "8px" }}>
              <div style={{ fontWeight: 700, fontSize: "var(--type-heading)", color: "var(--text-high)" }}>Seeker</div>
              <span className="badge badge-emerald">Free Account</span>
            </div>
            <div style={{ fontSize: "1.6rem", fontWeight: 700, color: "var(--text-high)" }}>$0</div>
            <ul style={{ listStyle: "none", display: "flex", flexDirection: "column", gap: "8px", fontSize: "var(--type-small)", color: "var(--text-mid)" }}>
              <li style={{ display: "flex", gap: "8px", alignItems: "center" }}><Check size={14} color="var(--emerald)" /> Everything in Guest</li>
              <li style={{ display: "flex", gap: "8px", alignItems: "center" }}><Check size={14} color="var(--emerald)" /> Saved charts &amp; Bhava Chalit</li>
              <li style={{ display: "flex", gap: "8px", alignItems: "center" }}><Check size={14} color="var(--emerald)" /> 5 AI consultations / day</li>
            </ul>
            {!user && (
              <button type="button" onClick={() => { closePricingModal(); openAuthModal(); }} className="native-btn" style={{ marginTop: "auto", padding: "9px", justifyContent: "center" }}>
                Sign in free
              </button>
            )}
          </div>

          {/* Plan 3: Jyotish Pro */}
          <div className="card" style={{ padding: "var(--space-5)", borderColor: "var(--accent-border)", display: "flex", flexDirection: "column", gap: "var(--space-3)" }}>
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "8px" }}>
              <div style={{ fontWeight: 700, fontSize: "var(--type-heading)", color: "var(--accent)", display: "flex", alignItems: "center", gap: "6px" }}>
                <Crown size={16} aria-hidden="true" /> Jyotish Pro
              </div>
              <span className="badge badge-gold">Full Depth</span>
            </div>
            <div style={{ fontSize: "1.6rem", fontWeight: 700, color: "var(--text-high)" }}>
              $9 <span style={{ fontSize: "var(--type-small)", fontWeight: 400, color: "var(--text-low)" }}>/ month</span>
            </div>
            <ul style={{ listStyle: "none", display: "flex", flexDirection: "column", gap: "8px", fontSize: "var(--type-small)", color: "var(--text-mid)" }}>
              <li style={{ display: "flex", gap: "8px", alignItems: "center" }}><Check size={14} color="var(--accent)" /> Full Shadbala, Bhavabala &amp; KP detail</li>
              <li style={{ display: "flex", gap: "8px", alignItems: "center" }}><Check size={14} color="var(--accent)" /> Extended Dashas, alerts &amp; Cheena PDF</li>
              <li style={{ display: "flex", gap: "8px", alignItems: "center" }}><Check size={14} color="var(--accent)" /> 100 AI consultations / day</li>
            </ul>
            <button
              type="button"
              onClick={handleUpgrade}
              disabled={loading || user?.tier === "pro"}
              className="btn-primary"
              style={{ marginTop: "auto", padding: "10px", fontWeight: 600 }}
            >
              {user?.tier === "pro" ? "Active Plan" : loading ? "Opening checkout..." : user ? "Upgrade to Pro" : "Sign in to Upgrade"}
            </button>
          </div>
        </div>

        {error && (
          <div role="alert" style={{ color: "var(--rose)", fontSize: "var(--type-small)" }}>
            {error}
          </div>
        )}
      </div>
    </div>
  );
};
