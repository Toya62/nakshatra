"use client";

import React, { useEffect, useRef } from "react";
import { ChevronLeft, ChevronRight, Calendar, X } from "lucide-react";
import { NakshatraLogo } from "@/components/NakshatraLogo";
import { useLanguage } from "@/context/LanguageContext";
import {
  KundaliIcon,
  DashaIcon,
  MatchingIcon,
  ConsultationIcon,
} from "@/components/VedicIcons";
import type { WorkspaceId } from "@/lib/workspaceRouting";

export type TabId = WorkspaceId;

interface Props {
  activeWorkspace: WorkspaceId;
  onWorkspaceChange: (workspace: WorkspaceId) => void;
  slim: boolean;
  onToggleSlim: () => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

const WORKSPACES: {
  id: WorkspaceId;
  labelEn: string;
  labelNe: string;
  subEn: string;
  subNe: string;
  Icon: React.ElementType;
}[] = [
  {
    id: "today",
    labelEn: "Today & Patro",
    labelNe: "आज र पात्रो",
    subEn: "Patro, Panchanga, Muhurta",
    subNe: "पात्रो, पञ्चाङ्ग, मुहूर्त",
    Icon: Calendar,
  },
  {
    id: "kundali",
    labelEn: "Kundali & Cheena",
    labelNe: "कुण्डली र चिना",
    subEn: "D1+D9, Vargas, Yogas, PDF",
    subNe: "लग्न+नवांश, योग, चिना",
    Icon: KundaliIcon,
  },
  {
    id: "timing",
    labelEn: "Dasha & Gochar",
    labelNe: "दशा र गोचर",
    subEn: "Vimshottari, Yogini, Transits",
    subNe: "दशा र हालको गोचर",
    Icon: DashaIcon,
  },
  {
    id: "milan",
    labelEn: "Match & Doshas",
    labelNe: "मिलान र दोष",
    subEn: "Ashtakoota, Mangalik, Kalsarpa",
    subNe: "गुण मिलान र दोष निवारण",
    Icon: MatchingIcon,
  },
  {
    id: "consult",
    labelEn: "Consult & Upaya",
    labelNe: "परामर्श र उपाय",
    subEn: "AI Jyotishi, Remedies, Sapana",
    subNe: "ज्योतिष परामर्श र उपाय",
    Icon: ConsultationIcon,
  },
];

export const Sidebar: React.FC<Props> = ({
  activeWorkspace,
  onWorkspaceChange,
  slim,
  onToggleSlim,
  mobileOpen,
  onCloseMobile,
}) => {
  const { lang } = useLanguage();
  const isNe = lang === "ne";
  const asideRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (!mobileOpen) return;
    const aside = asideRef.current;
    if (!aside) return;
    const focusables = aside.querySelectorAll<HTMLElement>(
      'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])'
    );
    const first = focusables[0];
    const last = focusables[focusables.length - 1];
    first?.focus();

    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        onCloseMobile();
        return;
      }
      if (e.key === "Tab" && focusables.length > 0) {
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last?.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first?.focus();
        }
      }
    };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [mobileOpen, onCloseMobile]);

  return (
    <>
      {mobileOpen && (
        <div
          className="sidebar-backdrop"
          onClick={onCloseMobile}
          aria-hidden="true"
        />
      )}

      <aside
        ref={asideRef}
        className={`app-sidebar${mobileOpen ? " open" : ""}`}
        role={mobileOpen ? "dialog" : undefined}
        aria-modal={mobileOpen ? true : undefined}
        aria-label={isNe ? "मुख्य कार्यक्षेत्र" : "Primary workspaces"}
        style={{
          position: "fixed",
          top: "56px",
          left: 0,
          bottom: 0,
          width: slim ? "72px" : "248px",
          background: "var(--bg-base)",
          borderRight: "1px solid var(--border-subtle)",
          display: "flex",
          flexDirection: "column",
          transition: "width 180ms cubic-bezier(0.16, 1, 0.3, 1), transform 180ms cubic-bezier(0.16, 1, 0.3, 1)",
          overflowY: "auto",
          overflowX: "hidden",
        }}
      >
        {/* Collapse toggle row */}
        <div
          className="desktop-only"
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: slim ? "center" : "space-between",
            padding: "12px 14px 6px",
          }}
        >
          {!slim && (
            <span
              style={{
                fontSize: "12px",
                fontWeight: 700,
                letterSpacing: "0.1em",
                textTransform: "uppercase",
                color: "var(--text-low)",
              }}
            >
              {isNe ? "कार्यक्षेत्र" : "Workspaces"}
            </span>
          )}
          <button
            type="button"
            onClick={onToggleSlim}
            aria-label={slim ? "Expand sidebar" : "Collapse sidebar"}
            title={slim ? "Expand sidebar" : "Collapse sidebar"}
            className="btn-icon"
            style={{
              background: "var(--bg-subtle)",
              border: "1px solid var(--border-subtle)",
              color: "var(--text-mid)",
              cursor: "pointer",
              width: "28px",
              height: "28px",
              borderRadius: "var(--radius-sm)",
              display: "inline-flex",
              alignItems: "center",
              justifyContent: "center",
            }}
          >
            {slim ? <ChevronRight size={15} aria-hidden="true" /> : <ChevronLeft size={15} aria-hidden="true" />}
          </button>
        </div>

        {/* Mobile drawer header */}
        <div
          className="mobile-only"
          style={{
            alignItems: "center",
            justifyContent: "space-between",
            padding: "12px 14px",
            borderBottom: "1px solid var(--border-subtle)",
            minHeight: "44px",
            flexShrink: 0,
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
            <NakshatraLogo size={26} />
            <span
              className="serif-display gold-gradient-text"
              style={{ fontSize: "0.95rem", fontWeight: 700, letterSpacing: "0.08em" }}
            >
              NAKSHATRA
            </span>
          </div>
          <button
            type="button"
            onClick={onCloseMobile}
            aria-label="Close navigation drawer"
            className="btn-icon"
            style={{
              width: "28px",
              height: "28px",
              background: "var(--bg-subtle)",
              border: "1px solid var(--border-subtle)",
              color: "var(--text-high)",
              borderRadius: "var(--radius-sm)",
              cursor: "pointer",
              display: "inline-flex",
              alignItems: "center",
              justifyContent: "center",
            }}
          >
            <X size={15} aria-hidden="true" />
          </button>
        </div>

        {/* 5 Workspaces */}
        <nav
          role="tablist"
          aria-label="Workspaces"
          style={{
            flex: 1,
            padding: "10px 10px",
            display: "flex",
            flexDirection: "column",
            gap: "4px",
          }}
        >
          {WORKSPACES.map(({ id, labelEn, labelNe, subEn, subNe, Icon }) => {
            const active = activeWorkspace === id;
            const label = isNe ? labelNe : labelEn;
            const sub = isNe ? subNe : subEn;
            return (
              <button
                key={id}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => {
                  onWorkspaceChange(id);
                  onCloseMobile();
                }}
                title={slim ? label : undefined}
                className={`workspace-nav-item${active ? " active" : ""}`}
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: "12px",
                  width: "100%",
                  padding: slim ? "11px 0" : "10px 12px",
                  justifyContent: slim ? "center" : "flex-start",
                  borderRadius: "8px",
                  border: active ? "1px solid var(--gold-border)" : "1px solid transparent",
                  background: active ? "var(--gold-dim)" : "transparent",
                  color: active ? "var(--gold-bright)" : "var(--text-mid)",
                  cursor: "pointer",
                  textAlign: "left",
                }}
              >
                <Icon size={18} strokeWidth={active ? 2.1 : 1.75} aria-hidden="true" style={{ flexShrink: 0 }} />
                {!slim && (
                  <span style={{ display: "flex", flexDirection: "column", minWidth: 0 }}>
                    <span style={{ fontSize: "0.92rem", fontWeight: active ? 600 : 500, lineHeight: 1.25 }}>
                      {label}
                    </span>
                    <span style={{ fontSize: "0.78rem", color: "var(--text-mid)", opacity: 0.85, lineHeight: 1.35, marginTop: "2px" }}>
                      {sub}
                    </span>
                  </span>
                )}
              </button>
            );
          })}
        </nav>
      </aside>
    </>
  );
};
