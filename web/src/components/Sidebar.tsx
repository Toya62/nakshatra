"use client";

import React from "react";
import {
  ChevronLeft,
  ChevronRight,
  Calendar,
  Menu,
  X,
  ShieldAlert,
  MoonStar,
} from "lucide-react";
import { NakshatraLogo } from "@/components/NakshatraLogo";
import { useLanguage } from "@/context/LanguageContext";
import {
  KundaliIcon,
  GocharIcon,
  DashaIcon,
  PanchangaIcon,
  MatchingIcon,
  MuhurthaIcon,
  RemediesIcon,
  ConsultationIcon,
  VarshaphalIcon,
  KalsarpIcon,
  SpecialLagnasIcon,
  ChakraIcon,
  RashiFalIcon,
} from "@/components/VedicIcons";

export type TabId =
  | "chart"
  | "transits"
  | "dasha"
  | "panchanga"
  | "calendar"
  | "compatibility"
  | "muhurtha"
  | "remedies"
  | "varshaphal"
  | "kalsarp"
  | "special-lagnas"
  | "chakra"
  | "rashi-fal"
  | "doshas"
  | "sapana-fal"
  | "consult";

interface Props {
  activeTab: TabId;
  onTabChange: (tab: TabId) => void;
  slim: boolean;
  onToggleSlim: () => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

const TABS: {
  id: TabId;
  label: string;
  Icon: React.ElementType;
  accent: {
    color: string;
    bg: string;
    border: string;
  };
  hint?: string;
}[] = [
  {
    id: "chart",
    label: "Birth Chart",
    Icon: KundaliIcon,
    accent: {
      color: "var(--graha-sun, #d97706)",
      bg: "rgba(217, 119, 6, 0.12)",
      border: "rgba(217, 119, 6, 0.28)",
    },
  },
  {
    id: "transits",
    label: "Transits (Gochar)",
    Icon: GocharIcon,
    accent: {
      color: "var(--graha-saturn, #2563eb)",
      bg: "rgba(37, 99, 235, 0.10)",
      border: "rgba(37, 99, 235, 0.25)",
    },
  },
  {
    id: "dasha",
    label: "Vimshottari Dasha",
    Icon: DashaIcon,
    accent: {
      color: "var(--graha-jupiter, #b45309)",
      bg: "rgba(180, 83, 9, 0.10)",
      border: "rgba(180, 83, 9, 0.25)",
    },
  },
  {
    id: "panchanga",
    label: "Daily Panchanga",
    Icon: PanchangaIcon,
    accent: {
      color: "var(--graha-mercury, #059669)",
      bg: "rgba(5, 150, 105, 0.10)",
      border: "rgba(5, 150, 105, 0.25)",
    },
  },
  {
    id: "calendar",
    label: "Calendar",
    Icon: Calendar,
    accent: {
      color: "var(--gold-vivid, #e5b94c)",
      bg: "rgba(229, 185, 76, 0.10)",
      border: "rgba(229, 185, 76, 0.25)",
    },
  },
  {
    id: "compatibility",
    label: "Kundali Matching",
    Icon: MatchingIcon,
    accent: {
      color: "var(--graha-venus, #e11d48)",
      bg: "rgba(225, 29, 72, 0.10)",
      border: "rgba(225, 29, 72, 0.25)",
    },
  },
  {
    id: "muhurtha",
    label: "Muhurtha & Horas",
    Icon: MuhurthaIcon,
    accent: {
      color: "var(--graha-sun, #d97706)",
      bg: "rgba(217, 119, 6, 0.10)",
      border: "rgba(217, 119, 6, 0.25)",
    },
  },
  {
    id: "remedies",
    label: "Remedies & Upayas",
    Icon: RemediesIcon,
    accent: {
      color: "var(--graha-rahu, #7c3aed)",
      bg: "rgba(124, 58, 237, 0.10)",
      border: "rgba(124, 58, 237, 0.25)",
    },
    hint: "Parashari & Lal Kitab",
  },
  {
    id: "varshaphal",
    label: "Varshaphal (Barsha Fal)",
    Icon: VarshaphalIcon,
    accent: {
      color: "var(--graha-sun, #d97706)",
      bg: "rgba(217, 119, 6, 0.10)",
      border: "rgba(217, 119, 6, 0.25)",
    },
    hint: "Annual Solar Return",
  },
  {
    id: "kalsarp",
    label: "Kalsarp Dosha",
    Icon: KalsarpIcon,
    accent: {
      color: "var(--graha-rahu, #7c3aed)",
      bg: "rgba(124, 58, 237, 0.10)",
      border: "rgba(124, 58, 237, 0.25)",
    },
    hint: "Rahu-Ketu nodal axis",
  },
  {
    id: "special-lagnas",
    label: "Special Lagnas",
    Icon: SpecialLagnasIcon,
    accent: {
      color: "var(--graha-venus, #e11d48)",
      bg: "rgba(225, 29, 72, 0.10)",
      border: "rgba(225, 29, 72, 0.25)",
    },
    hint: "Arudha, Upapada, Karakamsha & more",
  },
  {
    id: "chakra",
    label: "Chakra Systems",
    Icon: ChakraIcon,
    accent: {
      color: "var(--graha-mercury, #059669)",
      bg: "rgba(5, 150, 105, 0.10)",
      border: "rgba(5, 150, 105, 0.25)",
    },
    hint: "Navatara · Compound · Ghati",
  },
  {
    id: "rashi-fal",
    label: "Rashi Fal",
    Icon: RashiFalIcon,
    accent: {
      color: "var(--graha-moon, #0f766e)",
      bg: "rgba(15, 118, 110, 0.10)",
      border: "rgba(15, 118, 110, 0.25)",
    },
    hint: "Daily/Monthly/Yearly Moon-sign",
  },
  {
    id: "doshas",
    label: "Dosha Center",
    Icon: ShieldAlert,
    accent: {
      color: "#e11d48",
      bg: "rgba(225, 29, 72, 0.10)",
      border: "rgba(225, 29, 72, 0.25)",
    },
    hint: "Mangalik · Sade Sati · Kalsarpa",
  },
  {
    id: "sapana-fal",
    label: "Sapana Fal",
    Icon: MoonStar,
    accent: {
      color: "#8b5cf6",
      bg: "rgba(139, 92, 246, 0.10)",
      border: "rgba(139, 92, 246, 0.25)",
    },
    hint: "Dream Interpretation",
  },
];

const NAV_GROUPS: { groupKey: "groupKundali" | "groupToday" | "groupDashas" | "groupGuidance"; ids: TabId[] }[] = [
  { groupKey: "groupKundali", ids: ["chart", "special-lagnas", "chakra", "varshaphal"] },
  { groupKey: "groupToday", ids: ["calendar", "panchanga", "muhurtha", "rashi-fal", "transits"] },
  { groupKey: "groupDashas", ids: ["dasha", "doshas", "kalsarp"] },
  { groupKey: "groupGuidance", ids: ["compatibility", "remedies", "sapana-fal"] },
];

const CONSULT = {
  id: "consult" as TabId,
  label: "AI Consultation",
  Icon: ConsultationIcon,
  accent: {
    color: "#6366f1",
    bg: "rgba(99, 102, 241, 0.12)",
    border: "rgba(99, 102, 241, 0.30)",
  },
};

export const Sidebar: React.FC<Props> = ({
  activeTab,
  onTabChange,
  slim,
  onToggleSlim,
  mobileOpen,
  onCloseMobile,
}) => {
  const { t } = useLanguage();

  const getTabLabel = (id: TabId, fallback: string): string => {
    switch (id) {
      case "chart": return t.nav.chart;
      case "transits": return t.nav.transits;
      case "dasha": return t.nav.dasha;
      case "panchanga": return t.nav.panchanga;
      case "calendar": return t.nav.calendar;
      case "compatibility": return t.nav.compatibility;
      case "muhurtha": return t.nav.muhurtha;
      case "remedies": return t.nav.remedies;
      case "varshaphal": return t.nav.varshaphal;
      case "kalsarp": return t.nav.kalsarp;
      case "special-lagnas": return t.nav.special_lagnas;
      case "chakra": return t.nav.chakra;
      case "rashi-fal": return t.nav.rashi_fal;
      case "doshas": return t.nav.doshas;
      case "sapana-fal": return t.nav.sapana_fal;
      case "consult": return t.nav.consult;
      default: return fallback;
    }
  };

  const handleTab = (id: TabId) => {
    onTabChange(id);
    onCloseMobile();
  };

  return (
    <>
      {/* Mobile backdrop */}
      {mobileOpen && (
        <div
          className="sidebar-backdrop"
          style={{ display: "block" }}
          onClick={onCloseMobile}
          aria-hidden="true"
        />
      )}

      <aside
        className={`app-sidebar${mobileOpen ? " open" : ""}`}
        aria-label="Primary navigation"
        style={{
          background: "var(--bg-base)",
          borderRight: "1px solid var(--border-subtle)",
          display: "flex",
          flexDirection: "column",
          overflowX: "hidden",
          overflowY: "auto",
          transition: "width 0.25s ease",
          width: slim ? "var(--sidebar-w-slim)" : "var(--sidebar-w)",
        }}
      >
        {/* Desktop Sidebar Rail Header: collapse / expand toggle */}
        <div
          className="mobile-hide"
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: slim ? "center" : "space-between",
            padding: slim ? "10px 0" : "10px 14px",
            borderBottom: "1px solid var(--border-subtle)",
            minHeight: "44px",
            flexShrink: 0,
          }}
        >
          {!slim && (
            <span
              style={{
                fontSize: "11px",
                fontWeight: 700,
                letterSpacing: "0.14em",
                textTransform: "uppercase",
                color: "var(--text-low)",
                fontFamily: "var(--font-sans)",
                userSelect: "none",
              }}
            >
              Navigation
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
              transition: "all 0.18s ease",
            }}
            onMouseEnter={(e) => {
              e.currentTarget.style.borderColor = "var(--gold-border)";
              e.currentTarget.style.color = "var(--gold-vivid)";
              e.currentTarget.style.background = "var(--bg-input)";
            }}
            onMouseLeave={(e) => {
              e.currentTarget.style.borderColor = "var(--border-subtle)";
              e.currentTarget.style.color = "var(--text-mid)";
              e.currentTarget.style.background = "var(--bg-subtle)";
            }}
          >
            {slim ? <ChevronRight size={15} aria-hidden="true" /> : <ChevronLeft size={15} aria-hidden="true" />}
          </button>
        </div>

        {/* Mobile drawer header with Close [X] */}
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
            title="Close drawer"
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

        {/* Nav items */}
        <nav
          role="tablist"
          aria-label="App sections"
          style={{
            flex: 1,
            padding: "var(--space-3) var(--space-2)",
            display: "flex",
            flexDirection: "column",
            gap: "var(--space-1)",
          }}
        >
          {NAV_GROUPS.map((group) => (
            <div key={group.groupKey} style={{ display: "flex", flexDirection: "column", gap: "2px", marginBottom: "var(--space-2)" }}>
              {!slim ? (
                <div
                  style={{
                    fontSize: "10.5px",
                    fontWeight: 700,
                    letterSpacing: "0.1em",
                    textTransform: "uppercase",
                    color: "var(--text-low)",
                    padding: "6px 10px 3px",
                    userSelect: "none",
                  }}
                >
                  {t.nav[group.groupKey]}
                </div>
              ) : (
                <div style={{ height: "1px", background: "var(--border-subtle)", margin: "4px 10px" }} aria-hidden="true" />
              )}
              {group.ids.map((tabId) => {
                const tab = TABS.find((item) => item.id === tabId);
                if (!tab) return null;
                const { id, label, Icon, accent } = tab;
                const active = activeTab === id;
                const displayLabel = getTabLabel(id, label);
                return (
                  <button
                    key={id}
                    role="tab"
                    aria-selected={active}
                    aria-label={slim ? displayLabel : undefined}
                    title={slim ? displayLabel : undefined}
                    onClick={() => handleTab(id)}
                    style={{
                      display: "flex",
                      alignItems: "center",
                      gap: "var(--space-3)",
                      padding: slim ? "8px 0" : "7px 10px",
                      justifyContent: slim ? "center" : "flex-start",
                      width: "100%",
                      borderRadius: "var(--radius-md)",
                      border: "none",
                      borderLeft: active ? "3px solid var(--gold-vivid)" : "3px solid transparent",
                      background: active ? "linear-gradient(90deg, var(--gold-dim) 0%, transparent 100%)" : "transparent",
                      color: active ? "var(--text-high)" : "var(--text-mid)",
                      fontFamily: "var(--font-sans)",
                      fontSize: "0.875rem",
                      fontWeight: active ? 600 : 500,
                      cursor: "pointer",
                      transition: "transform 160ms cubic-bezier(0.16, 1, 0.3, 1), background 0.18s ease, color 0.18s ease",
                      whiteSpace: "nowrap",
                      overflow: "hidden",
                      flexShrink: 0,
                    }}
                    onMouseEnter={(e) => {
                      if (!active) {
                        e.currentTarget.style.background = "var(--bg-subtle)";
                        e.currentTarget.style.color = "var(--text-high)";
                      }
                    }}
                    onMouseLeave={(e) => {
                      if (!active) {
                        e.currentTarget.style.background = "transparent";
                        e.currentTarget.style.color = "var(--text-mid)";
                      }
                    }}
                  >
                    <div
                      style={{
                        width: "32px",
                        height: "32px",
                        borderRadius: "8px",
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "center",
                        flexShrink: 0,
                        background: active ? accent.bg : "var(--bg-subtle)",
                        border: `1px solid ${active ? accent.border : "var(--border-subtle)"}`,
                        color: active ? accent.color : "var(--text-mid)",
                        boxShadow: active ? `0 0 10px ${accent.bg}` : "none",
                        transition: "background 0.18s ease, border-color 0.18s ease, color 0.18s ease",
                      }}
                      aria-hidden="true"
                    >
                      <Icon size={20} style={{ color: active ? accent.color : "currentColor" }} />
                    </div>
                    {!slim && (
                      <span style={{ overflow: "hidden", textOverflow: "ellipsis", letterSpacing: "0.01em" }}>
                        {displayLabel}
                      </span>
                    )}
                  </button>
                );
              })}
            </div>
          ))}

          {/* Divider before AI Consultation */}
          <div
            style={{
              borderTop: "1px solid var(--border-subtle)",
              margin: "var(--space-2) 0",
            }}
            role="separator"
          />

          {/* Consultation — bottom-aligned, third-eye indigo & gold tinted */}
          {(() => {
            const { id, label, Icon, accent } = CONSULT;
            const active = activeTab === id;
            const displayLabel = getTabLabel(id, label);
            return (
              <button
                role="tab"
                aria-selected={active}
                aria-label={slim ? displayLabel : undefined}
                title={slim ? displayLabel : undefined}
                onClick={() => handleTab(id)}
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: "var(--space-3)",
                  padding: slim ? "8px 0" : "7px 10px",
                  justifyContent: slim ? "center" : "flex-start",
                  width: "100%",
                  borderRadius: "var(--radius-md)",
                  border: "none",
                  borderLeft: active ? "3px solid var(--gold-vivid)" : "3px solid transparent",
                  background: active
                    ? "linear-gradient(90deg, var(--gold-dim) 0%, transparent 100%)"
                    : "var(--gold-dim)",
                  color: active ? "var(--gold-bright)" : "var(--gold-vivid)",
                  fontFamily: "var(--font-sans)",
                  fontSize: "0.875rem",
                  fontWeight: active ? 600 : 500,
                  cursor: "pointer",
                  transition: "all 0.18s ease",
                  whiteSpace: "nowrap",
                  overflow: "hidden",
                  flexShrink: 0,
                }}
              >
                <div
                  style={{
                    width: "32px",
                    height: "32px",
                    borderRadius: "8px",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    flexShrink: 0,
                    background: active ? accent.bg : "var(--bg-input)",
                    border: `1px solid ${active ? accent.border : "var(--gold-border)"}`,
                    color: active ? accent.color : "var(--gold-vivid)",
                    boxShadow: active ? `0 0 12px ${accent.bg}` : "0 0 6px var(--gold-dim)",
                    transition: "all 0.18s ease",
                  }}
                  aria-hidden="true"
                >
                  <Icon size={20} style={{ color: active ? accent.color : "currentColor" }} />
                </div>
                {!slim && <span style={{ letterSpacing: "0.01em" }}>{displayLabel}</span>}
              </button>
            );
          })()}
        </nav>
      </aside>
    </>
  );
};

/** Hamburger button — rendered inside the header on mobile */
export const HamburgerButton: React.FC<{
  open: boolean;
  onToggle: () => void;
}> = ({ open, onToggle }) => (
  <button
    onClick={onToggle}
    aria-label={open ? "Close navigation menu" : "Open navigation menu"}
    aria-expanded={open}
    className="btn-ghost mobile-only"
    style={{ padding: "6px", display: "none" }}
  >
    <Menu size={20} aria-hidden="true" />
  </button>
);
