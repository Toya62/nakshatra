"use client";

import React, { useState, useEffect } from "react";
import { Navbar } from "@/components/Navbar";
import { Sidebar } from "@/components/Sidebar";
import { ActiveNativeBar } from "@/components/ActiveNativeBar";
import { SavedChartsBar } from "@/components/SavedChartsBar";
import { LagnaBoundaryBanner } from "@/components/LagnaBoundaryBanner";
import { ObservatoryHero } from "@/components/ObservatoryHero";
import { BirthForm } from "@/components/BirthForm";
import { TodayWorkspace } from "@/components/TodayWorkspace";
import { KundaliWorkspace } from "@/components/KundaliWorkspace";
import { TimingWorkspace } from "@/components/TimingWorkspace";
import { MilanWorkspace } from "@/components/MilanWorkspace";
import { ConsultWorkspace } from "@/components/ConsultWorkspace";
import { CheenaPrintView } from "@/components/CheenaPrintView";
import { BottomNav } from "@/components/BottomNav";
import { BirthDataInput, ChartData, getBirthKey } from "@/lib/types";
import { fetchChart, checkApiHealth, acknowledgeAlerts, fetchProactiveAlertsFull, ProactiveAlert } from "@/lib/api";
import { normalizeChartData } from "@/lib/chartData";
import { Sparkles } from "lucide-react";
import { getRandomBirthData, NEUTRAL_SSR_BIRTH_DATA, isPersonalDob } from "@/lib/randomBirth";
import {
  WorkspaceId,
  WorkspaceRoute,
  WORKSPACE_DEFAULT_SUBTAB,
  resolveHashToWorkspace,
  routeToHash,
} from "@/lib/workspaceRouting";

const VARGAS = [
  "D1", "D2", "D3", "D4", "D7", "D9", "D10",
  "D12", "D16", "D20", "D24", "D27", "D30", "D40", "D45", "D60",
];

const DEFAULT_BIRTH_DATA: BirthDataInput = NEUTRAL_SSR_BIRTH_DATA;

export default function Home() {
  const [route, setRoute] = useState<WorkspaceRoute>({
    workspace: "kundali",
    subTab: "overview",
  });
  const [apiStatus, setApiStatus] = useState<"connected" | "offline" | "checking">("checking");
  const [selectedVarga, setSelectedVarga] = useState("D1");
  const [legalModalOpen, setLegalModalOpen] = useState(false);
  const [sidebarSlim, setSidebarSlim] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [showBirthEditor, setShowBirthEditor] = useState(false);

  const [birthData, setBirthData] = useState<BirthDataInput>(DEFAULT_BIRTH_DATA);
  const [chartData, setChartData] = useState<ChartData | null>(null);
  const [loadingChart, setLoadingChart] = useState(false);
  const [chartError, setChartError] = useState<string | null>(null);
  const [printNotice, setPrintNotice] = useState<string | null>(null);
  const [alerts, setAlerts] = useState<ProactiveAlert[]>([]);
  const [alertsDismissed, setAlertsDismissed] = useState(false);
  const [alertSnapshot, setAlertSnapshot] = useState<Record<string, unknown> | null>(null);
  const [alertChartHash, setAlertChartHash] = useState("default");

  useEffect(() => {
    if (!chartData) return;
    let cancelled = false;
    let sid: string | undefined;
    try {
      sid = localStorage.getItem("nakshatra_session_id") || undefined;
    } catch {}
    fetchProactiveAlertsFull(birthData, sid)
      .then((data) => {
        if (!cancelled) {
          setAlerts(data.alerts);
          setAlertSnapshot(data.snapshot);
          setAlertChartHash(data.chart_hash);
          setAlertsDismissed(false);
        }
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [birthData, chartData]);

  useEffect(() => {
    checkApiHealth().then(({ status }) => {
      setApiStatus(status === "connected" ? "connected" : "offline");
    });
  }, []);

  const updateRoute = (next: WorkspaceRoute) => {
    setRoute(next);
    const hash = routeToHash(next);
    try {
      localStorage.setItem("nakshatra_active_tab", hash);
      if (typeof window !== "undefined") {
        window.history.replaceState(null, "", `#${hash}`);
      }
    } catch {}
  };

  const handleWorkspaceChange = (workspace: WorkspaceId) => {
    updateRoute({
      workspace,
      subTab: WORKSPACE_DEFAULT_SUBTAB[workspace],
    });
  };

  const handleSubTabChange = (subTab: string) => {
    updateRoute({ workspace: route.workspace, subTab });
  };

  const handleVargaChange = (v: string) => {
    setSelectedVarga(v);
    try {
      localStorage.setItem("nakshatra_selected_varga", v);
    } catch {}
  };

  const handleToggleSlim = () => {
    setSidebarSlim((prev) => {
      const next = !prev;
      try {
        localStorage.setItem("nakshatra_sidebar_slim", String(next));
      } catch {}
      return next;
    });
  };

  const handleCalculateChart = async (data: BirthDataInput) => {
    const oldKey = getBirthKey(birthData);
    const newKey = getBirthKey(data);
    if (oldKey !== newKey) {
      try {
        localStorage.removeItem("nakshatra_consultation_messages");
        localStorage.setItem("nakshatra_consult_chart_key", newKey);
      } catch {}
    }

    setBirthData(data);
    setLoadingChart(true);
    setChartError(null);
    try {
      const chart = await fetchChart(data);
      setChartData(chart);
      setShowBirthEditor(false);
      try {
        localStorage.setItem("nakshatra_birth_data", JSON.stringify(data));
        localStorage.setItem("nakshatra_chart_data", JSON.stringify(chart));
      } catch {}
    } catch (e: unknown) {
      setChartError((e as Error).message);
    } finally {
      setLoadingChart(false);
    }
  };

  useEffect(() => {
    const resolvedFromHash = resolveHashToWorkspace(window.location.hash);
    if (resolvedFromHash) {
      setRoute(resolvedFromHash);
    } else {
      try {
        const savedTab = localStorage.getItem("nakshatra_active_tab");
        const resolvedSaved = resolveHashToWorkspace(savedTab);
        if (resolvedSaved) {
          setRoute(resolvedSaved);
          window.history.replaceState(null, "", `#${routeToHash(resolvedSaved)}`);
        }
      } catch {}
    }

    const onHashChange = () => {
      const resolved = resolveHashToWorkspace(window.location.hash);
      if (resolved) {
        setRoute(resolved);
        try {
          localStorage.setItem("nakshatra_active_tab", routeToHash(resolved));
        } catch {}
      }
    };
    window.addEventListener("hashchange", onHashChange);

    try {
      const savedSlim = localStorage.getItem("nakshatra_sidebar_slim");
      if (savedSlim !== null) setSidebarSlim(savedSlim === "true");

      const savedVarga = localStorage.getItem("nakshatra_selected_varga");
      if (savedVarga && VARGAS.includes(savedVarga)) setSelectedVarga(savedVarga);
    } catch {}

    let activeBirth = getRandomBirthData();
    let hasValidSavedBirth = false;
    try {
      const savedBirth = localStorage.getItem("nakshatra_birth_data");
      if (savedBirth) {
        const parsedBirth = JSON.parse(savedBirth);
        if (parsedBirth && parsedBirth.year && !isPersonalDob(parsedBirth)) {
          activeBirth = parsedBirth;
          hasValidSavedBirth = true;
          setBirthData(parsedBirth);
        } else {
          localStorage.removeItem("nakshatra_birth_data");
          localStorage.removeItem("nakshatra_chart_data");
          setBirthData(activeBirth);
        }
      } else {
        setBirthData(activeBirth);
      }
    } catch {
      setBirthData(activeBirth);
    }

    let hasCachedChart = false;
    if (hasValidSavedBirth) {
      try {
        const savedChart = localStorage.getItem("nakshatra_chart_data");
        if (savedChart) {
          const parsedChart = JSON.parse(savedChart);
          if (parsedChart && parsedChart.planets && parsedChart.houses && !isPersonalDob(parsedChart.birth_data)) {
            // Same normalization as fetchChart: a cached payload is the raw
            // API shape (birth_data, ayanamsa string), not ChartData.
            setChartData(normalizeChartData(parsedChart));
            hasCachedChart = true;
          }
        }
      } catch {}
    }

    if (!hasCachedChart) {
      handleCalculateChart(activeBirth);
    }

    return () => {
      window.removeEventListener("hashchange", onHashChange);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handlePrintCheena = () => {
    if (typeof window !== "undefined") {
      setPrintNotice(
        "Opening print dialog. Choose 'Save as PDF' to export Cheena. If blocked, allow popups/print for this site."
      );
      window.setTimeout(() => setPrintNotice(null), 5000);
      window.print();
    }
  };

  return (
    <div
      className={`app-shell${sidebarSlim ? " sidebar-slim" : ""}`}
      style={{ position: "relative" }}
    >
      <Navbar
        apiStatus={apiStatus}
        mobileMenuOpen={mobileMenuOpen}
        onToggleMobile={() => setMobileMenuOpen((v) => !v)}
        onToggleSlim={handleToggleSlim}
        sidebarSlim={sidebarSlim}
      />

      <Sidebar
        activeWorkspace={route.workspace}
        onWorkspaceChange={handleWorkspaceChange}
        slim={sidebarSlim}
        onToggleSlim={handleToggleSlim}
        mobileOpen={mobileMenuOpen}
        onCloseMobile={() => setMobileMenuOpen(false)}
      />

      <main
        className="app-main fade-up"
        style={{
          padding: "var(--space-5)",
          maxWidth: "1440px",
          width: "100%",
          display: "flex",
          flexDirection: "column",
          gap: "var(--space-4)",
        }}
        key={route.workspace}
      >
        <ActiveNativeBar
          birthData={birthData}
          chartData={chartData}
          isEditing={showBirthEditor}
          onEditBirth={() => setShowBirthEditor((v) => !v)}
          onOpenCheena={handlePrintCheena}
        />

        {route.workspace === "kundali" && (
          <SavedChartsBar
            birthData={birthData}
            onSelectChart={handleCalculateChart}
          />
        )}

        <LagnaBoundaryBanner
          chartData={chartData}
          birthData={birthData}
          onTestBirthTime={handleCalculateChart}
          onEditBirth={() => setShowBirthEditor(true)}
        />

        {!chartData && (
          <ObservatoryHero
            chartData={chartData}
            onEditBirth={() => setShowBirthEditor(true)}
            onOpenConsult={() => handleWorkspaceChange("consult")}
          />
        )}

        {(showBirthEditor || !chartData) && (
          <BirthForm
            initialData={birthData}
            onSubmit={handleCalculateChart}
            onCancel={chartData ? () => setShowBirthEditor(false) : undefined}
            loading={loadingChart}
          />
        )}

        {chartError && (
          <div
            className="card"
            style={{ padding: "var(--space-4)", color: "var(--rose)", borderColor: "var(--rose)" }}
            role="alert"
          >
            Failed to compute chart: {chartError}
          </div>
        )}

        {!alertsDismissed && alerts.length > 0 && (
          <div
            className="card"
            style={{
              padding: "var(--space-2) var(--space-4)",
              borderColor: "var(--border-subtle)",
              borderLeft: "3px solid var(--gold-primary)",
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              gap: "var(--space-3)",
              flexWrap: "wrap",
              fontSize: "var(--type-micro)",
            }}
            role="region"
            aria-label="Active period alerts"
          >
            <div style={{ display: "flex", alignItems: "center", flexWrap: "wrap", gap: "var(--space-3)", flex: 1 }}>
              {alerts.map((a) => (
                <div key={a.kind} style={{ display: "flex", alignItems: "baseline", gap: "6px", flexWrap: "wrap" }}>
                  <strong style={{ color: "var(--gold-vivid)" }}>{a.title}:</strong>
                  <span style={{ color: "var(--text-mid)" }}>{a.detail}</span>
                </div>
              ))}
            </div>
            <button
              type="button"
              className="native-btn"
              onClick={async () => {
                try {
                  const sid = localStorage.getItem("nakshatra_session_id") || undefined;
                  if (sid && alertSnapshot) {
                    await acknowledgeAlerts(sid, alertChartHash, alertSnapshot);
                  }
                } catch {}
                setAlertsDismissed(true);
              }}
              style={{ padding: "2px 8px" }}
            >
              Dismiss
            </button>
          </div>
        )}

        {printNotice && (
          <div
            className="card"
            style={{
              padding: "var(--space-3) var(--space-4)",
              color: "var(--gold-bright)",
              borderColor: "var(--gold-border)",
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              gap: "var(--space-3)",
              fontSize: "var(--type-small)",
            }}
            role="status"
          >
            <span>{printNotice}</span>
            <button
              type="button"
              className="native-btn"
              onClick={() => setPrintNotice(null)}
              style={{ padding: "2px 8px" }}
            >
              Dismiss
            </button>
          </div>
        )}

        {route.workspace === "today" && (
          <TodayWorkspace
            subTab={route.subTab}
            onSubTabChange={handleSubTabChange}
            birthData={birthData}
            hasChart={!!chartData}
          />
        )}

        {route.workspace === "kundali" && (
          <KundaliWorkspace
            subTab={route.subTab}
            onSubTabChange={handleSubTabChange}
            birthData={birthData}
            chartData={chartData}
            loadingChart={loadingChart}
            chartError={chartError}
            selectedVarga={selectedVarga}
            onVargaChange={handleVargaChange}
            onPrintCheena={handlePrintCheena}
          />
        )}

        {route.workspace === "timing" && (
          <TimingWorkspace
            subTab={route.subTab}
            onSubTabChange={handleSubTabChange}
            birthData={birthData}
            chartData={chartData}
            onNavigateToKundali={() => handleWorkspaceChange("kundali")}
          />
        )}

        {route.workspace === "milan" && (
          <MilanWorkspace
            subTab={route.subTab}
            onSubTabChange={handleSubTabChange}
            birthData={birthData}
            hasChart={!!chartData}
          />
        )}

        {route.workspace === "consult" && (
          <ConsultWorkspace
            subTab={route.subTab}
            onSubTabChange={handleSubTabChange}
            birthData={birthData}
            hasChart={!!chartData}
          />
        )}

        {chartData && <CheenaPrintView chart={chartData} birth={birthData} />}
      </main>

      <BottomNav
        activeWorkspace={route.workspace}
        onWorkspaceChange={handleWorkspaceChange}
      />

      {legalModalOpen && (
        <div
          style={{
            position: "fixed",
            inset: 0,
            background: "var(--bg-overlay)",
            backdropFilter: "blur(8px)",
            zIndex: 300,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            padding: "var(--space-5)",
          }}
          onClick={() => setLegalModalOpen(false)}
        >
          <div
            className="card"
            style={{
              maxWidth: "680px",
              width: "100%",
              padding: "var(--space-8)",
              maxHeight: "85vh",
              overflowY: "auto",
            }}
            onClick={(e) => e.stopPropagation()}
          >
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                marginBottom: "var(--space-4)",
              }}
            >
              <h3
                style={{ fontSize: "1.15rem", fontWeight: 600, color: "var(--text-high)", display: "flex", alignItems: "center", gap: "var(--space-2)" }}
              >
                <Sparkles size={18} color="var(--gold-vivid)" aria-hidden="true" />
                Legal, Licensing &amp; Classical Rights
              </h3>
              <button
                onClick={() => setLegalModalOpen(false)}
                className="btn-ghost"
                aria-label="Close legal notice"
              >
                ✕
              </button>
            </div>

            <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-4)", fontSize: "var(--type-label)", color: "var(--text-high)", lineHeight: 1.6 }}>
              <div style={{ padding: "12px 16px", background: "var(--gold-dim)", borderRadius: "var(--radius-sm)", border: "1px solid var(--gold-border)" }}>
                <strong style={{ color: "var(--gold-bright)" }}>Swiss Ephemeris Dual Licensing (Astrodienst AG / pyswisseph):</strong>
                <p style={{ marginTop: "4px", color: "var(--text-mid)", fontSize: "var(--type-micro)" }}>
                  The astronomical engine uses Swiss Ephemeris (`pyswisseph`), copyright © 1997–2026 Astrodienst AG.
                  Nakshatra is released as open source under GNU AGPL-3.0. Closed-source commercial products incorporating
                  Swiss Ephemeris require a commercial license directly from Astrodienst AG.
                </p>
              </div>

              <div>
                <strong style={{ color: "var(--cyan-vivid)" }}>Classical Scripture Attribution:</strong>
                <ul style={{ marginTop: "6px", paddingLeft: "18px", color: "var(--text-mid)", fontSize: "var(--type-micro)" }}>
                  <li><strong>Brihat Parashara Hora Shastra (BPHS):</strong> Root Sanskrit verses in public domain; English commentary (R. Santhanam 1984) referenced for educational study.</li>
                  <li><strong>Saravali &amp; Phaladeepika:</strong> Classical Sanskrit treatises in public domain.</li>
                  <li><strong>Modern Commentaries:</strong> Indexed as fair use research excerpts for scriptural grounding.</li>
                </ul>
              </div>

              <div style={{ padding: "12px 16px", background: "var(--emerald-dim)", borderRadius: "var(--radius-sm)", border: "1px solid rgba(16,185,129,0.25)" }}>
                <strong style={{ color: "var(--emerald)" }}>Zero Data Retention &amp; GDPR Privacy:</strong>
                <p style={{ marginTop: "4px", color: "var(--text-mid)", fontSize: "var(--type-micro)" }}>
                  All calculations run entirely in memory. Exact coordinates, birth times, and questions are never persisted to databases or server logs.
                </p>
              </div>
            </div>
          </div>
        </div>
      )}

      <footer
        className="no-print app-footer"
        style={{
          padding: "16px var(--space-6)",
          borderTop: "1px solid var(--border-subtle)",
          textAlign: "center",
          fontSize: "var(--type-micro)",
          color: "var(--text-low)",
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          flexWrap: "wrap",
          gap: "var(--space-3)",
        }}
      >
        <div>Nakshatra · Swiss Ephemeris (pyswisseph) · BPHS Classical RAG</div>
        <div style={{ display: "flex", gap: "var(--space-4)", alignItems: "center" }}>
          <span>Ayanamsa: {(birthData.ayanamsa ?? "").replace("jhora_", "JHora ").replace(/_/g, " ")}</span>
          <span>·</span>
          <span>{birthData.house_system}</span>
          <button
            onClick={() => setLegalModalOpen(true)}
            style={{
              background: "transparent",
              border: "none",
              color: "var(--gold-bright)",
              cursor: "pointer",
              fontSize: "var(--type-micro)",
              textDecoration: "underline",
            }}
          >
            Licensing &amp; Legal
          </button>
        </div>
      </footer>
    </div>
  );
}
