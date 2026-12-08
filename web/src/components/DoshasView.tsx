"use client";

import React, { useEffect, useState } from "react";
import { ErrorRetryState } from "@/ui/ErrorRetryState";
import { ShieldAlert, CheckCircle2, Orbit, ArrowRight } from "lucide-react";
import { BirthDataInput } from "@/lib/types";
import { DoshaCenterReport, fetchDoshas } from "@/lib/api";
import { useLanguage } from "@/context/LanguageContext";
import { EmptyState } from "./EmptyState";

interface Props {
  birth?: BirthDataInput;
  onOpenKalsarp?: () => void;
}

export const DoshasView: React.FC<Props> = ({ birth, onOpenKalsarp }) => {
  const { t, lang, num } = useLanguage();
  const isNe = lang === "ne";
  const [report, setReport] = useState<DoshaCenterReport | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [retryNonce, setRetryNonce] = useState(0);

  useEffect(() => {
    if (!birth) return;
    let active = true;
    setLoading(true);
    setError(null);
    fetchDoshas(birth)
      .then((data) => {
        if (active) setReport(data);
      })
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : "Failed to load doshas");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [birth, retryNonce]);

  if (!birth) {
    return <EmptyState icon={ShieldAlert} title={t.doshas.title} description={t.doshas.subtitle} />;
  }

  const translateSign = (s: string) =>
    isNe ? t.zodiac.signs[s as keyof typeof t.zodiac.signs] || s : s;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-6)" }}>
      <header style={{ borderBottom: "1px solid var(--border-subtle)", paddingBottom: "var(--space-4)" }}>
        <div style={{ display: "flex", alignItems: "center", gap: "var(--space-2)" }}>
          <ShieldAlert size={20} color="var(--gold-vivid)" aria-hidden="true" />
          <h2 className="serif-section" style={{ margin: 0, color: "var(--text-high)" }}>
            {t.doshas.title}
          </h2>
        </div>
        <p style={{ margin: "6px 0 0", fontSize: "var(--type-small)", color: "var(--text-mid)" }}>
          {t.doshas.subtitle}
        </p>
      </header>

      {loading && (
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))", gap: "var(--space-4)" }}>
          {[1, 2, 3].map((i) => (
            <div key={i} className="skeleton" style={{ height: "180px", borderRadius: "var(--radius-md)" }} />
          ))}
        </div>
      )}

      {error && <ErrorRetryState message={error} onRetry={() => setRetryNonce((n) => n + 1)} />}

      {report && !loading && (
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(290px, 1fr))", gap: "var(--space-5)" }}>
          {/* 1. Mangalik (Kuja) Dosha */}
          <section
            style={{
              padding: "var(--space-5)",
              background: "var(--bg-card)",
              border: "1px solid var(--border-card)",
              borderTop: `3px solid ${report.mangalik.is_manglik && !report.mangalik.is_cancelled ? "var(--rose)" : "var(--emerald)"}`,
              borderRadius: "var(--radius-md)",
              display: "flex",
              flexDirection: "column",
              gap: "var(--space-3)",
            }}
          >
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "var(--space-2)" }}>
              <h3 style={{ margin: 0, fontSize: "var(--type-heading)", color: "var(--text-high)" }}>
                {t.doshas.mangalikTitle}
              </h3>
              <span
                className="chip"
                style={{
                  fontSize: "var(--type-micro)",
                  borderColor: report.mangalik.is_manglik && !report.mangalik.is_cancelled ? "rgba(244,63,94,0.35)" : "rgba(16,185,129,0.35)",
                  color: report.mangalik.is_manglik && !report.mangalik.is_cancelled ? "var(--rose)" : "var(--emerald)",
                }}
              >
                {report.mangalik.is_cancelled
                  ? t.doshas.mangalikCancelled
                  : report.mangalik.is_manglik
                    ? t.doshas.mangalikPresent
                    : t.doshas.mangalikAbsent}
              </span>
            </div>

            <div style={{ display: "flex", gap: "var(--space-4)", fontSize: "var(--type-small)", color: "var(--text-mid)", fontVariantNumeric: "tabular-nums" }}>
              <span>
                {isNe ? "तीव्रता" : "Severity"}: <strong style={{ color: "var(--text-high)" }}>{report.mangalik.severity}</strong>
              </span>
              <span>
                {isNe ? "अङ्क" : "Score"}: <strong style={{ color: "var(--gold-bright)" }}>{num(report.mangalik.score)}</strong>
              </span>
            </div>

            {report.mangalik.cancellations.length > 0 && (
              <div style={{ borderTop: "1px solid var(--border-subtle)", paddingTop: "var(--space-2)" }}>
                <div style={{ fontSize: "var(--type-micro)", fontWeight: 600, color: "var(--emerald)", marginBottom: "4px", display: "flex", alignItems: "center", gap: "4px" }}>
                  <CheckCircle2 size={13} aria-hidden="true" />
                  {t.doshas.cancellationsLabel}
                </div>
                <ul style={{ margin: 0, paddingLeft: "18px", fontSize: "var(--type-small)", color: "var(--text-mid)", lineHeight: 1.5 }}>
                  {report.mangalik.cancellations.map((c, idx) => (
                    <li key={idx}>{c}</li>
                  ))}
                </ul>
              </div>
            )}
          </section>

          {/* 2. Shani Sade Sati & Dhaiya */}
          <section
            style={{
              padding: "var(--space-5)",
              background: "var(--bg-card)",
              border: "1px solid var(--border-card)",
              borderTop: `3px solid ${report.sade_sati.sade_sati_active || report.sade_sati.dhaiya_active ? "var(--amber)" : "var(--emerald)"}`,
              borderRadius: "var(--radius-md)",
              display: "flex",
              flexDirection: "column",
              gap: "var(--space-3)",
            }}
          >
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "var(--space-2)" }}>
              <h3 style={{ margin: 0, fontSize: "var(--type-heading)", color: "var(--text-high)" }}>
                {t.doshas.sadeSatiTitle}
              </h3>
              <span
                className="chip"
                style={{
                  fontSize: "var(--type-micro)",
                  borderColor: report.sade_sati.sade_sati_active || report.sade_sati.dhaiya_active ? "rgba(245,158,11,0.35)" : "rgba(16,185,129,0.35)",
                  color: report.sade_sati.sade_sati_active || report.sade_sati.dhaiya_active ? "var(--amber)" : "var(--emerald)",
                }}
              >
                {report.sade_sati.sade_sati_active
                  ? t.doshas.sadeSatiActive
                  : report.sade_sati.dhaiya_active
                    ? t.doshas.dhaiyaActive
                    : t.doshas.shaniClear}
              </span>
            </div>

            <div style={{ fontSize: "var(--type-small)", color: "var(--text-high)", fontWeight: 500 }}>
              {report.sade_sati.phase}
            </div>

            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "var(--space-2)", borderTop: "1px solid var(--border-subtle)", paddingTop: "var(--space-2)", fontSize: "var(--type-micro)", color: "var(--text-mid)" }}>
              <div>
                <div style={{ color: "var(--text-low)" }}>{t.doshas.natalMoonSign}</div>
                <strong style={{ color: "var(--text-high)", fontSize: "var(--type-small)" }}>{translateSign(report.sade_sati.natal_moon_sign)}</strong>
              </div>
              <div>
                <div style={{ color: "var(--text-low)" }}>{t.doshas.transitSaturnSign}</div>
                <strong style={{ color: "var(--cyan-vivid)", fontSize: "var(--type-small)" }}>{translateSign(report.sade_sati.transit_saturn_sign)}</strong>
              </div>
              <div>
                <div style={{ color: "var(--text-low)" }}>{t.doshas.houseFromMoon}</div>
                <strong style={{ color: "var(--gold-bright)", fontSize: "var(--type-small)", fontVariantNumeric: "tabular-nums" }}>
                  {num(report.sade_sati.house_from_moon)}
                </strong>
              </div>
            </div>
          </section>

          {/* 3. Kalsarpa Yoga / Dosha */}
          <section
            style={{
              padding: "var(--space-5)",
              background: "var(--bg-card)",
              border: "1px solid var(--border-card)",
              borderTop: `3px solid ${report.kalsarp.has_kalsarp ? "var(--amber)" : "var(--emerald)"}`,
              borderRadius: "var(--radius-md)",
              display: "flex",
              flexDirection: "column",
              gap: "var(--space-3)",
            }}
          >
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "var(--space-2)" }}>
              <h3 style={{ margin: 0, fontSize: "var(--type-heading)", color: "var(--text-high)", display: "flex", alignItems: "center", gap: "6px" }}>
                <Orbit size={16} color="var(--gold-vivid)" aria-hidden="true" />
                {t.doshas.kalsarpTitle}
              </h3>
              <span
                className="chip"
                style={{
                  fontSize: "var(--type-micro)",
                  color: report.kalsarp.has_kalsarp ? "var(--amber)" : "var(--emerald)",
                }}
              >
                {report.kalsarp.has_kalsarp
                  ? report.kalsarp.kalsarp_type || report.kalsarp.classification || "Active"
                  : isNe
                    ? "कालसर्प योग छैन"
                    : "None"}
              </span>
            </div>

            <p style={{ margin: 0, fontSize: "var(--type-small)", color: "var(--text-mid)", lineHeight: 1.55 }}>
              {report.kalsarp.description ||
                (report.kalsarp.has_kalsarp
                  ? (isNe ? "राहु र केतुको अक्ष भित्र ग्रहहरू सीमित छन्।" : "Planets are hemmed along the Rahu-Ketu nodal axis.")
                  : (isNe ? "जन्म कुण्डली कालसर्प दोषबाट मुक्त छ।" : "Your natal chart is free from Kalsarpa Dosha."))}
            </p>

            {onOpenKalsarp && (
              <button
                type="button"
                onClick={onOpenKalsarp}
                className="chip"
                style={{ alignSelf: "flex-start", marginTop: "auto", fontSize: "var(--type-micro)" }}
              >
                <span>{t.doshas.viewFullKalsarp}</span>
                <ArrowRight size={13} aria-hidden="true" />
              </button>
            )}
          </section>
        </div>
      )}
    </div>
  );
};
