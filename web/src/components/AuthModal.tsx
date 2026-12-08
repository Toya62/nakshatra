"use client";

import React, { useEffect, useRef, useState } from "react";
import { Eye, EyeOff, Lock, Mail, User, X } from "lucide-react";
import { useAuth } from "@/context/AuthContext";

declare global {
  interface Window {
    google?: {
      accounts?: {
        id?: {
          initialize: (cfg: {
            client_id: string;
            callback: (resp: { credential?: string }) => void;
          }) => void;
          renderButton: (el: HTMLElement, opts: Record<string, unknown>) => void;
        };
      };
    };
  }
}

export const AuthModal: React.FC = () => {
  const { authModalOpen, closeAuthModal, login, register, loginGoogle } = useAuth();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const googleBtnRef = useRef<HTMLDivElement>(null);

  const googleClientId = process.env.NEXT_PUBLIC_GOOGLE_CLIENT_ID || "";

  useEffect(() => {
    if (!authModalOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") closeAuthModal();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [authModalOpen, closeAuthModal]);

  useEffect(() => {
    if (!authModalOpen || !googleClientId || !googleBtnRef.current) return;
    let cancelled = false;

    const initGoogle = () => {
      if (cancelled || !window.google?.accounts?.id || !googleBtnRef.current) return;
      window.google.accounts.id.initialize({
        client_id: googleClientId,
        callback: async (resp) => {
          if (!resp.credential) return;
          setError(null);
          setSubmitting(true);
          try {
            await loginGoogle(resp.credential);
          } catch (err) {
            setError((err as Error).message);
          } finally {
            setSubmitting(false);
          }
        },
      });
      googleBtnRef.current.innerHTML = "";
      window.google.accounts.id.renderButton(googleBtnRef.current, {
        theme: "outline",
        size: "large",
        width: 340,
      });
    };

    if (window.google?.accounts?.id) {
      initGoogle();
    } else if (!document.querySelector('script[src="https://accounts.google.com/gsi/client"]')) {
      const script = document.createElement("script");
      script.src = "https://accounts.google.com/gsi/client";
      script.async = true;
      script.defer = true;
      script.onload = initGoogle;
      document.head.appendChild(script);
    }

    return () => {
      cancelled = true;
    };
  }, [authModalOpen, googleClientId, loginGoogle]);

  if (!authModalOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      if (mode === "login") {
        await login(email, password);
      } else {
        await register(email, password, name);
      }
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="auth-modal-title"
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
        if (e.target === e.currentTarget) closeAuthModal();
      }}
    >
      <div
        className="card"
        style={{
          width: "100%",
          maxWidth: "420px",
          padding: "var(--space-6)",
          borderColor: "var(--gold-border)",
          position: "relative",
          display: "flex",
          flexDirection: "column",
          gap: "var(--space-4)",
        }}
      >
        <button
          type="button"
          onClick={closeAuthModal}
          aria-label="Close sign in dialog"
          className="native-btn"
          style={{ position: "absolute", top: "14px", right: "14px", padding: "6px" }}
        >
          <X size={16} aria-hidden="true" />
        </button>

        <div>
          <h2
            id="auth-modal-title"
            style={{ fontFamily: "var(--font-serif)", fontSize: "var(--type-title)", color: "var(--text-high)" }}
          >
            {mode === "login" ? "Sign in to Nakshatra" : "Create Free Account"}
          </h2>
          <p style={{ fontSize: "var(--type-small)", color: "var(--text-mid)", marginTop: "4px" }}>
            {mode === "login"
              ? "Unlock 5 daily AI consultations and saved chart history."
              : "Start with 5 free AI readings every day. Birth charts remain unlimited."}
          </p>
        </div>

        <div style={{ display: "flex", gap: "8px" }}>
          <button
            type="button"
            className={mode === "login" ? "btn-primary" : "native-btn"}
            style={{ flex: 1, padding: "8px" }}
            onClick={() => { setMode("login"); setError(null); }}
          >
            Sign In
          </button>
          <button
            type="button"
            className={mode === "register" ? "btn-primary" : "native-btn"}
            style={{ flex: 1, padding: "8px" }}
            onClick={() => { setMode("register"); setError(null); }}
          >
            Register
          </button>
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: "8px", alignItems: "center" }}>
          {googleClientId ? (
            <div ref={googleBtnRef} />
          ) : (
            <button
              type="button"
              onClick={() =>
                setError(
                  "Google Sign-In needs NEXT_PUBLIC_GOOGLE_CLIENT_ID and GOOGLE_OAUTH_CLIENT_ID configured.",
                )
              }
              className="native-btn"
              style={{
                width: "100%",
                padding: "9px 12px",
                justifyContent: "center",
                gap: "8px",
                fontWeight: 600,
              }}
            >
              <svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true">
                <path fill="#4285F4" d="M23.5 12.3c0-.8-.1-1.6-.2-2.3H12v4.5h6.5c-.3 1.5-1.1 2.7-2.4 3.6v3h3.9c2.3-2.1 3.5-5.2 3.5-8.8z" />
                <path fill="#34A853" d="M12 24c3.2 0 6-1.1 8-3l-3.9-3c-1.1.7-2.5 1.2-4.1 1.2-3.2 0-5.8-2.1-6.8-5H1.2v3.1C3.2 21.3 7.3 24 12 24z" />
                <path fill="#FBBC05" d="M5.2 14.2c-.2-.7-.4-1.4-.4-2.2s.2-1.5.4-2.2V6.7H1.2C.4 8.3 0 10.1 0 12s.4 3.7 1.2 5.3l4-3.1z" />
                <path fill="#EA4335" d="M12 4.8c1.8 0 3.3.6 4.6 1.8l3.4-3.4C17.9 1.2 15.2 0 12 0 7.3 0 3.2 2.7 1.2 6.7l4 3.1c1-2.9 3.6-5 6.8-5z" />
              </svg>
              <span>{mode === "login" ? "Continue with Google" : "Sign up with Google"}</span>
            </button>
          )}
          <div style={{ fontSize: "var(--type-micro)", color: "var(--text-low)" }}>or continue with email</div>
        </div>

        <form onSubmit={handleSubmit} style={{ display: "flex", flexDirection: "column", gap: "var(--space-3)" }}>
          {mode === "register" && (
            <label style={{ display: "flex", flexDirection: "column", gap: "4px", fontSize: "var(--type-small)" }}>
              <span style={{ color: "var(--text-mid)", display: "flex", alignItems: "center", gap: "6px" }}>
                <User size={13} aria-hidden="true" /> Name
              </span>
              <input
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Your name"
                className="obs-input"
              />
            </label>
          )}

          <label style={{ display: "flex", flexDirection: "column", gap: "4px", fontSize: "var(--type-small)" }}>
            <span style={{ color: "var(--text-mid)", display: "flex", alignItems: "center", gap: "6px" }}>
              <Mail size={13} aria-hidden="true" /> Email
            </span>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
              className="obs-input"
            />
          </label>

          <label style={{ display: "flex", flexDirection: "column", gap: "4px", fontSize: "var(--type-small)" }}>
            <span style={{ color: "var(--text-mid)", display: "flex", alignItems: "center", gap: "6px" }}>
              <Lock size={13} aria-hidden="true" /> Password
            </span>
            <div style={{ position: "relative", display: "flex", alignItems: "center" }}>
              <input
                type={showPassword ? "text" : "password"}
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="At least 8 characters"
                className="obs-input"
                style={{ paddingRight: "38px" }}
              />
              <button
                type="button"
                onClick={() => setShowPassword((v) => !v)}
                aria-label={showPassword ? "Hide password" : "Show password"}
                style={{
                  position: "absolute",
                  right: "8px",
                  background: "transparent",
                  border: "none",
                  color: "var(--text-low)",
                  cursor: "pointer",
                  padding: "4px",
                  display: "flex",
                  alignItems: "center",
                }}
              >
                {showPassword ? <EyeOff size={15} aria-hidden="true" /> : <Eye size={15} aria-hidden="true" />}
              </button>
            </div>
          </label>

          {error && (
            <div role="alert" style={{ color: "var(--rose)", fontSize: "var(--type-small)" }}>
              {error}
            </div>
          )}

          <button type="submit" disabled={submitting} className="btn-primary" style={{ padding: "10px", fontWeight: 600 }}>
            {submitting ? "Please wait..." : mode === "login" ? "Sign In" : "Create Account"}
          </button>
        </form>
      </div>
    </div>
  );
};
