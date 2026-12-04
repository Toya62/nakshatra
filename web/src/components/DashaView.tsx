"use client";

import React, { useEffect, useState } from "react";
import { VimshottariData, BirthDataInput, ChartData } from "@/lib/types";
import { ExtendedDashasReport, ExtendedDashaSystem, fetchExtendedDashas } from "@/lib/api";
import { TimelineView } from "@/components/TimelineView";
import { EmptyState } from "@/components/EmptyState";
import { Clock, ChevronDown, ChevronRight, Activity, Calendar, Layers } from "lucide-react";
import { useLanguage } from "@/context/LanguageContext";

interface Props {
  dashas?: VimshottariData;
  birth?: BirthDataInput;
  chart?: ChartData | null;
  onNavigateToChart?: () => void;
}

export const DashaView: React.FC<Props> = ({ dashas, birth, chart, onNavigateToChart }) => {
  const { t, lang, num } = useLanguage();
  const isNe = lang === "ne";
  const [expandedKey, setExpandedKey] = useState<string | null>(null);
  const [activeMode, setActiveMode] = useState<"timeline" | "cards" | "yogini" | "tribhagi">("timeline");
  const [tribhagiVariant, setTribhagiVariant] = useState<"balanced" | "unbalanced">("balanced");
  const [extendedData, setExtendedData] = useState<ExtendedDashasReport | null>(null);
  const [extLoading, setExtLoading] = useState(false);

  useEffect(() => {
    if (!birth || (activeMode !== "yogini" && activeMode !== "tribhagi") || extendedData) return;
    let active = true;
    setExtLoading(true);
    fetchExtendedDashas(birth)
      .then((res) => {
        if (active) setExtendedData(res);
      })
      .catch(() => {})
      .finally(() => {
        if (active) setExtLoading(false);
      });
    return () => {
      active = false;
    };
  }, [birth, activeMode, extendedData]);

  useEffect(() => {
    setExtendedData(null);
  }, [birth]);

  if (!dashas) {
    return (
      <EmptyState
        icon={Clock}
        title={t.dasha.emptyTitle}
        description={t.dasha.emptyDesc}
        actionLabel={onNavigateToChart ? t.dasha.goToChart : undefined}
        onAction={onNavigateToChart}
      />
    );
  }

  const computeProgress = (startStr: string, endStr: string): number => {
    try {
      const start = new Date(startStr.replace("Z", "")).getTime();
      const end = new Date(endStr.replace("Z", "")).getTime();
      const now = Date.now();
      if (now <= start) return 0;
      if (now >= end) return 100;
      return Math.min(100, Math.max(0, ((now - start) / (end - start)) * 100));
    } catch {
      return 0;
    }
  };

  const mdProgress = dashas.current_md ? computeProgress(dashas.current_md.start, dashas.current_md.end) : 0;
  const adProgress = dashas.current_ad ? computeProgress(dashas.current_ad.start, dashas.current_ad.end) : 0;
  const pdProgress = dashas.current_pd ? computeProgress(dashas.current_pd.start, dashas.current_pd.end) : 0;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-4)" }}>
      {/* Top View Selector Bar */}
      {birth && (
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "var(--space-2)" }}>
          <div style={{ display: "flex", gap: "var(--space-2)", flexWrap: "wrap" }}>
            <button
              onClick={() => setActiveMode("timeline")}
              className={`chip${activeMode === "timeline" ? " active" : ""}`}
              aria-pressed={activeMode === "timeline"}
            >
              <Calendar size={14} aria-hidden="true" />
              {t.dasha.viewTimeline}
            </button>
            <button
              onClick={() => setActiveMode("cards")}
              className={`chip${activeMode === "cards" ? " active" : ""}`}
              aria-pressed={activeMode === "cards"}
            >
              <Activity size={14} aria-hidden="true" />
              {t.dasha.viewCards}
            </button>
            <button
              onClick={() => setActiveMode("yogini")}
              className={`chip${activeMode === "yogini" ? " active" : ""}`}
              aria-pressed={activeMode === "yogini"}
            >
              <Layers size={14} aria-hidden="true" />
              {isNe ? "योगिनी दशा (३६ वर्ष)" : "Yogini (36y)"}
            </button>
            <button
              onClick={() => setActiveMode("tribhagi")}
              className={`chip${activeMode === "tribhagi" ? " active" : ""}`}
              aria-pressed={activeMode === "tribhagi"}
            >
              <Layers size={14} aria-hidden="true" />
              {isNe ? "त्रिभागी दशा (८०/४० वर्ष)" : "Tribhagi (80y/40y)"}
            </button>
          </div>
        </div>
      )}

      {/* Render Mode 3 & 4: Yogini or Tribhagi Dasha */}
      {(activeMode === "yogini" || activeMode === "tribhagi") && birth && (() => {
        const sys: ExtendedDashaSystem | null = extendedData
          ? activeMode === "yogini"
            ? extendedData.yogini
            : tribhagiVariant === "balanced"
              ? extendedData.tribhagi_balanced
              : extendedData.tribhagi_unbalanced
          : null;
        return (
          <div className="card" style={{ padding: "var(--space-5)", display: "flex", flexDirection: "column", gap: "var(--space-4)" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "var(--space-2)" }}>
              <div>
                <h3 style={{ margin: 0, fontSize: "var(--type-heading)", fontWeight: 700, color: "var(--text-high)" }}>
                  {activeMode === "yogini"
                    ? (isNe ? "योगिनी दशा प्रणाली (३६ वर्षीय चक्र)" : "Yogini Dasha System (36-Year Cycle)")
                    : (isNe ? "त्रिभागी दशा प्रणाली" : "Tribhagi Dasha System")}
                </h3>
                {sys?.current_md && (
                  <p style={{ margin: "4px 0 0", fontSize: "var(--type-small)", color: "var(--gold-bright)" }}>
                    {isNe ? "वर्तमान:" : "Active:"}{" "}
                    <strong>{sys.current_md.yogini ? `${sys.current_md.yogini} (${sys.current_md.lord})` : sys.current_md.lord}</strong>
                    {sys.current_ad ? ` / ${sys.current_ad.yogini || sys.current_ad.lord}` : ""}
                  </p>
                )}
              </div>
              {activeMode === "tribhagi" && (
                <div style={{ display: "flex", gap: "var(--space-1)" }}>
                  <button
                    type="button"
                    onClick={() => setTribhagiVariant("balanced")}
                    className={`chip${tribhagiVariant === "balanced" ? " active" : ""}`}
                  >
                    {isNe ? "सन्तुलित (८० वर्ष)" : "Balanced (80y)"}
                  </button>
                  <button
                    type="button"
                    onClick={() => setTribhagiVariant("unbalanced")}
                    className={`chip${tribhagiVariant === "unbalanced" ? " active" : ""}`}
                  >
                    {isNe ? "असन्तुलित (४० वर्ष)" : "Unbalanced (40y)"}
                  </button>
                </div>
              )}
            </div>

            {extLoading && <div className="skeleton" style={{ height: "160px", borderRadius: "var(--radius-md)" }} />}

            {sys && !extLoading && (
              <div style={{ borderTop: "1px solid var(--border-subtle)" }}>
                {sys.mahadashas.slice(0, 12).map((md, idx) => {
                  const rowKey = `${sys.system}-${idx}-${md.start}`;
                  const isOpen = expandedKey === rowKey;
                  const title = md.yogini
                    ? `${md.yogini} (${isNe ? (t.planets.names[md.lord as keyof typeof t.planets.names] || md.lord) : md.lord})`
                    : (isNe ? (t.planets.names[md.lord as keyof typeof t.planets.names] || md.lord) : md.lord);
                  return (
                    <div key={rowKey} style={{ borderBottom: "1px solid var(--border-subtle)" }}>
                      <button
                        type="button"
                        onClick={() => setExpandedKey(isOpen ? null : rowKey)}
                        style={{
                          width: "100%",
                          display: "flex",
                          alignItems: "center",
                          justifyContent: "space-between",
                          gap: "var(--space-2)",
                          padding: "10px 4px",
                          background: "transparent",
                          border: "none",
                          color: "var(--text-high)",
                          cursor: "pointer",
                          textAlign: "left",
                          fontVariantNumeric: "tabular-nums",
                        }}
                      >
                        <span style={{ display: "flex", alignItems: "center", gap: "8px", fontWeight: 600 }}>
                          {isOpen ? <ChevronDown size={15} /> : <ChevronRight size={15} />}
                          {title}
                        </span>
                        <span style={{ fontSize: "var(--type-micro)", color: "var(--text-mid)", fontFamily: "var(--font-mono)" }}>
                          {num(md.start.slice(0, 10))} {" -> "} {num(md.end.slice(0, 10))} ({num(md.duration_years)} {t.dasha.years})
                        </span>
                      </button>
                      {isOpen && md.subs && (
                        <div style={{ padding: "0 12px 12px 26px", display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(210px, 1fr))", gap: "6px" }}>
                          {md.subs.map((ad, sIdx) => (
                            <div
                              key={sIdx}
                              style={{
                                padding: "6px 10px",
                                borderRadius: "var(--radius-sm)",
                                background: "var(--bg-subtle)",
                                fontSize: "var(--type-micro)",
                                display: "flex",
                                justifyContent: "space-between",
                                gap: "6px",
                                fontVariantNumeric: "tabular-nums",
                              }}
                            >
                              <strong style={{ color: "var(--gold-bright)" }}>
                                {ad.yogini ? `${ad.yogini} (${ad.lord})` : ad.lord}
                              </strong>
                              <span style={{ color: "var(--text-mid)" }}>{num(ad.start.slice(0, 10))}</span>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        );
      })()}

      {/* Render Mode 1: Rich Interactive 120-Year Life Timeline */}
      {activeMode === "timeline" && birth && (
        <TimelineView birth={birth} chart={chart} />
      )}

      {/* Render Mode 2: Classical Progress & Tree View */}
      {(!birth || activeMode === "cards") && (
        <>
          {/* Header Overview Card */}
          <div className="card" style={{ padding: "var(--space-5)" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "var(--space-4)", flexWrap: "wrap", gap: "var(--space-2)" }}>
              <div>
                <h3 style={{ fontSize: "var(--type-heading)", fontWeight: 700, display: "flex", alignItems: "center", gap: "var(--space-2)", color: "var(--text-high)" }}>
                  <Clock size={18} color="var(--gold-vivid)" aria-hidden="true" />
                  {t.dasha.title}
                </h3>
                <p style={{ fontSize: "var(--type-micro)", color: "var(--text-mid)", marginTop: "2px" }}>
                  {t.dasha.subtitle}
                </p>
              </div>

              <div style={{ display: "flex", gap: "var(--space-2)", flexWrap: "wrap" }}>
                <span className="badge badge-gold">
                  {t.dasha.birthNakshatra}: {dashas.birth_nakshatra} ({lang === "ne" ? (t.planets.names[dashas.birth_nakshatra_lord as keyof typeof t.planets.names] || dashas.birth_nakshatra_lord) : dashas.birth_nakshatra_lord})
                </span>
                <span className="badge badge-cyan">
                  {t.dasha.balance}: {lang === "ne" ? (t.planets.names[dashas.balance_lord as keyof typeof t.planets.names] || dashas.balance_lord) : dashas.balance_lord} ({num(dashas.balance_years.toFixed(2))} {t.dasha.years})
                </span>
              </div>
            </div>

            {/* Current Periods Progress Grid */}
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))", gap: "var(--space-4)" }}>
              {/* MD */}
              {dashas.current_md && (
                <div style={{ background: "var(--bg-subtle)", padding: "var(--space-4)", borderRadius: "var(--radius-sm)", border: "1px solid var(--gold-border)" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", marginBottom: "var(--space-1)" }}>
                    <span style={{ fontSize: "var(--type-micro)", color: "var(--text-mid)", letterSpacing: "0.05em" }}>{t.dasha.mahadasha}</span>
                    <span style={{ fontSize: "var(--type-label)", color: "var(--gold-bright)", fontWeight: 700 }}>{num(mdProgress.toFixed(1))}%</span>
                  </div>
                  <h4 style={{ fontSize: "1.2rem", fontWeight: 700, color: "var(--gold-bright)", marginBottom: "var(--space-2)" }}>
                    {lang === "ne" ? (t.planets.names[dashas.current_md.lord as keyof typeof t.planets.names] || dashas.current_md.lord) : dashas.current_md.lord}
                  </h4>
                  <div style={{ width: "100%", height: "6px", background: "var(--border-subtle)", borderRadius: "3px", overflow: "hidden", marginBottom: "var(--space-2)" }}>
                    <div style={{ width: `${mdProgress}%`, height: "100%", background: "var(--gold-vivid)" }} />
                  </div>
                  <p style={{ fontSize: "var(--type-micro)", color: "var(--text-mid)", fontFamily: "var(--font-mono)" }}>
                    {num(dashas.current_md.start.slice(0, 10))} → {num(dashas.current_md.end.slice(0, 10))}
                  </p>
                </div>
              )}

              {/* AD */}
              {dashas.current_ad && (
                <div style={{ background: "var(--bg-subtle)", padding: "var(--space-4)", borderRadius: "var(--radius-sm)", border: "1px solid rgba(56,189,248,0.25)" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", marginBottom: "var(--space-1)" }}>
                    <span style={{ fontSize: "var(--type-micro)", color: "var(--text-mid)", letterSpacing: "0.05em" }}>{t.dasha.antardasha}</span>
                    <span style={{ fontSize: "var(--type-label)", color: "var(--cyan-vivid)", fontWeight: 700 }}>{num(adProgress.toFixed(1))}%</span>
                  </div>
                  <h4 style={{ fontSize: "1.2rem", fontWeight: 700, color: "var(--cyan-vivid)", marginBottom: "var(--space-2)" }}>
                    {lang === "ne" ? (t.planets.names[dashas.current_ad.lord as keyof typeof t.planets.names] || dashas.current_ad.lord) : dashas.current_ad.lord}
                  </h4>
                  <div style={{ width: "100%", height: "6px", background: "var(--border-subtle)", borderRadius: "3px", overflow: "hidden", marginBottom: "var(--space-2)" }}>
                    <div style={{ width: `${adProgress}%`, height: "100%", background: "var(--cyan-vivid)" }} />
                  </div>
                  <p style={{ fontSize: "var(--type-micro)", color: "var(--text-mid)", fontFamily: "var(--font-mono)" }}>
                    {num(dashas.current_ad.start.slice(0, 10))} → {num(dashas.current_ad.end.slice(0, 10))}
                  </p>
                </div>
              )}

              {/* PD */}
              {dashas.current_pd && (
                <div style={{ background: "var(--bg-subtle)", padding: "var(--space-4)", borderRadius: "var(--radius-sm)", border: "1px solid var(--border-subtle)" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", marginBottom: "var(--space-1)" }}>
                    <span style={{ fontSize: "var(--type-micro)", color: "var(--text-mid)", letterSpacing: "0.05em" }}>{t.dasha.pratyantardasha}</span>
                    <span style={{ fontSize: "var(--type-label)", color: "var(--text-high)", fontWeight: 700 }}>{num(pdProgress.toFixed(1))}%</span>
                  </div>
                  <h4 style={{ fontSize: "1.2rem", fontWeight: 700, color: "var(--text-high)", marginBottom: "var(--space-2)" }}>
                    {lang === "ne" ? (t.planets.names[dashas.current_pd.lord as keyof typeof t.planets.names] || dashas.current_pd.lord) : dashas.current_pd.lord}
                  </h4>
                  <div style={{ width: "100%", height: "6px", background: "var(--border-subtle)", borderRadius: "3px", overflow: "hidden", marginBottom: "var(--space-2)" }}>
                    <div style={{ width: `${pdProgress}%`, height: "100%", background: "var(--gold-vivid)" }} />
                  </div>
                  <p style={{ fontSize: "var(--type-micro)", color: "var(--text-mid)", fontFamily: "var(--font-mono)" }}>
                    {num(dashas.current_pd.start.slice(0, 10))} → {num(dashas.current_pd.end.slice(0, 10))}
                  </p>
                </div>
              )}
            </div>
          </div>

          {/* Mahadasha Timeline Accordion */}
          <div className="card" style={{ padding: "var(--space-5)" }}>
            <h4 style={{ fontSize: "var(--type-heading)", fontWeight: 700, marginBottom: "var(--space-3)", color: "var(--text-high)" }}>
              {t.dasha.timelineTree}
            </h4>

            <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-2)" }}>
              {dashas.mahadashas.map((md, idx) => {
                const itemKey = `${md.lord}-${md.start}-${idx}`;
                const isCurrent = dashas.current_md?.lord === md.lord;
                const isExpanded = expandedKey === itemKey;

                return (
                  <div
                    key={itemKey}
                    style={{
                      background: isCurrent ? "var(--gold-dim)" : "var(--bg-subtle)",
                      border: isCurrent ? "1px solid var(--gold-border)" : "1px solid var(--border-subtle)",
                      borderRadius: "var(--radius-sm)",
                      overflow: "hidden",
                    }}
                  >
                    <div
                      onClick={() => setExpandedKey(isExpanded ? null : itemKey)}
                      style={{
                        padding: "var(--space-3) var(--space-4)",
                        display: "flex",
                        justifyContent: "space-between",
                        alignItems: "center",
                        cursor: "pointer",
                      }}
                      role="button"
                      aria-expanded={isExpanded}
                      tabIndex={0}
                      onKeyDown={(e) => {
                        if (e.key === "Enter" || e.key === " ") {
                          e.preventDefault();
                          setExpandedKey(isExpanded ? null : itemKey);
                        }
                      }}
                    >
                      <div style={{ display: "flex", alignItems: "center", gap: "var(--space-2)" }}>
                        {isExpanded ? <ChevronDown size={15} aria-hidden="true" /> : <ChevronRight size={15} aria-hidden="true" />}
                        <span style={{ fontWeight: 600, color: isCurrent ? "var(--gold-bright)" : "var(--text-high)" }}>
                          {lang === "ne" ? `${t.planets.names[md.lord as keyof typeof t.planets.names] || md.lord} महादशा` : `${md.lord} Mahadasha`}
                        </span>
                        {isCurrent && <span className="badge badge-gold">{t.dasha.activeNow}</span>}
                      </div>

                      <span style={{ fontSize: "var(--type-label)", color: "var(--text-mid)", fontFamily: "var(--font-mono)" }}>
                        {num(md.start.slice(0, 10))} → {num(md.end.slice(0, 10))} ({md.duration_years ? `${num(md.duration_years.toFixed(1))} ${t.dasha.years}` : ""})
                      </span>
                    </div>

                    {isExpanded && md.subs && (
                      <div style={{ padding: "0 var(--space-4) var(--space-3) var(--space-6)", display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(min(100%, 150px), 1fr))", gap: "var(--space-2)" }}>
                        {md.subs.map((ad, adIdx) => (
                          <div
                            key={`${ad.lord}-${ad.start}-${adIdx}`}
                            style={{
                              background: "var(--bg-input)",
                              padding: "var(--space-2) var(--space-3)",
                              borderRadius: "var(--radius-sm)",
                              border: "1px solid var(--border-subtle)",
                            }}
                          >
                            <div style={{ fontWeight: 600, fontSize: "var(--type-label)", color: "var(--cyan-vivid)" }}>
                              {lang === "ne" ? (t.planets.names[ad.lord as keyof typeof t.planets.names] || ad.lord) : ad.lord}
                            </div>
                            <div style={{ fontSize: "var(--type-micro)", color: "var(--text-mid)", fontFamily: "var(--font-mono)" }}>
                              {num(ad.start.slice(0, 10))} → {num(ad.end.slice(0, 10))}
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        </>
      )}
    </div>
  );
};
