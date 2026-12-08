"use client";

import React, { useEffect, useState } from "react";
import { ChevronDown, ChevronUp, Sparkles } from "lucide-react";
import { ChartData } from "@/lib/types";
import { useLanguage } from "@/context/LanguageContext";

interface Props {
  chartData: ChartData | null;
  onEditBirth: () => void;
  onOpenConsult: () => void;
}

const STORAGE_KEY = "nakshatra_hero_collapsed";

const RASHI_SPOKES = Array.from({ length: 12 }, (_, i) => {
  const rad = (i * 30 * Math.PI) / 180;
  return {
    x1: 160 + 52 * Math.cos(rad),
    y1: 160 + 52 * Math.sin(rad),
    x2: 160 + 148 * Math.cos(rad),
    y2: 160 + 148 * Math.sin(rad),
  };
});

const NAKSHATRA_TICKS = Array.from({ length: 27 }, (_, i) => {
  const rad = (i * (360 / 27) * Math.PI) / 180;
  return {
    x1: 160 + 132 * Math.cos(rad),
    y1: 160 + 132 * Math.sin(rad),
    x2: 160 + 142 * Math.cos(rad),
    y2: 160 + 142 * Math.sin(rad),
  };
});

export const ObservatoryHero: React.FC<Props> = ({
  chartData,
  onEditBirth,
  onOpenConsult,
}) => {
  const { lang } = useLanguage();
  const isNe = lang === "ne";
  const [collapsed, setCollapsed] = useState(false);

  useEffect(() => {
    try {
      if (localStorage.getItem(STORAGE_KEY) === "1") {
        setCollapsed(true);
      }
    } catch {}
  }, []);

  const toggleCollapsed = () => {
    setCollapsed((prev) => {
      const next = !prev;
      try {
        localStorage.setItem(STORAGE_KEY, next ? "1" : "0");
      } catch {}
      return next;
    });
  };

  if (collapsed) {
    return (
      <div
        style={{
          display: "flex",
          justifyContent: "flex-end",
          marginTop: "-4px",
        }}
      >
        <button
          type="button"
          onClick={toggleCollapsed}
          className="native-btn"
          style={{ fontSize: "var(--type-micro)" }}
        >
          <ChevronDown size={13} aria-hidden="true" />
          <span>{isNe ? "परिचय ब्यानर देखाउनुहोस्" : "Show observatory banner"}</span>
        </button>
      </div>
    );
  }

  return (
    <section
      aria-label={isNe ? "नक्षत्र परिचय" : "Nakshatra Observatory Overview"}
      style={{
        position: "relative",
        overflow: "hidden",
        borderRadius: "var(--radius-md)",
        border: "1px solid var(--gold-border)",
        background:
          "radial-gradient(circle at 82% 50%, rgba(197, 160, 89, 0.12) 0%, transparent 52%), var(--bg-card)",
        padding: "clamp(20px, 3vw, 34px) clamp(20px, 3.5vw, 40px)",
        display: "grid",
        gridTemplateColumns: "minmax(0, 1.45fr) minmax(180px, 0.75fr)",
        alignItems: "center",
        gap: "var(--space-6)",
      }}
      className="observatory-hero"
    >
      <button
        type="button"
        onClick={toggleCollapsed}
        className="native-btn"
        aria-label={isNe ? "ब्यानर लुकाउनुहोस्" : "Hide observatory banner"}
        style={{
          position: "absolute",
          top: "12px",
          right: "12px",
          zIndex: 3,
          fontSize: "var(--type-micro)",
          color: "var(--text-low)",
          padding: "4px 10px",
        }}
      >
        <ChevronUp size={13} aria-hidden="true" />
        <span>{isNe ? "लुकाउनुहोस्" : "Hide"}</span>
      </button>

      <div
        style={{
          display: "flex",
          flexDirection: "column",
          gap: "var(--space-3)",
          minWidth: 0,
          position: "relative",
          zIndex: 2,
        }}
      >
        <h1
          style={{
            fontFamily: "var(--font-serif)",
            fontSize: "clamp(1.4rem, 2.3vw, 2.05rem)",
            fontWeight: 600,
            lineHeight: 1.2,
            letterSpacing: "0.015em",
            color: "var(--text-high)",
            margin: 0,
          }}
        >
          {isNe ? (
            "शास्त्रीय ज्योतिष। गणितीय शुद्धता।"
          ) : (
            <>
              Classical Jyotish.
              <br />
              Engine-Verified Precision.
            </>
          )}
        </h1>

        <p
          style={{
            fontSize: "var(--type-small)",
            lineHeight: 1.55,
            color: "var(--text-mid)",
            margin: 0,
            maxWidth: "58ch",
          }}
        >
          {isNe
            ? "Swiss Ephemeris (लाहिरी) मा आधारित कुण्डली, षोडशवर्ग, विंशोत्तरी दशा र प्रमाणित शास्त्रीय AI परामर्श।"
            : "Sidereal Swiss Ephemeris charts, 16 Vargas, Vimshottari and Yogini Dashas, and AI consultation grounded in Brihat Parashara Hora Shastra."}
        </p>

        <div
          style={{
            display: "flex",
            flexWrap: "wrap",
            alignItems: "center",
            gap: "var(--space-2)",
            marginTop: "var(--space-1)",
          }}
        >
          <button
            type="button"
            onClick={onOpenConsult}
            className="btn-primary"
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: "8px",
              padding: "9px 18px",
              fontSize: "var(--type-small)",
              fontWeight: 600,
              minHeight: "40px",
            }}
          >
            <Sparkles size={15} aria-hidden="true" />
            <span>{isNe ? "AI ज्योतिष परामर्श" : "Ask AI Astrologer"}</span>
          </button>

          <button
            type="button"
            onClick={onEditBirth}
            className="native-btn"
            style={{ minHeight: "40px", padding: "8px 14px" }}
          >
            {chartData
              ? isNe
                ? "नयाँ कुण्डली बनाउनुहोस्"
                : "New Birth Chart"
              : isNe
                ? "जन्म विवरण राख्नुहोस्"
                : "Enter Birth Details"}
          </button>
        </div>
      </div>

      <div
        aria-hidden="true"
        className="observatory-hero-dial"
        style={{
          display: "flex",
          justifyContent: "center",
          alignItems: "center",
          position: "relative",
          zIndex: 1,
        }}
      >
        <svg
          width="210"
          height="210"
          viewBox="0 0 320 320"
          fill="none"
          style={{ maxWidth: "100%", height: "auto" }}
        >
          <circle cx="160" cy="160" r="148" stroke="var(--gold-primary)" strokeOpacity="0.22" strokeWidth="1.2" />
          <circle cx="160" cy="160" r="142" stroke="var(--gold-primary)" strokeOpacity="0.45" strokeWidth="1.5" />
          <circle cx="160" cy="160" r="110" stroke="var(--gold-primary)" strokeOpacity="0.24" strokeWidth="1" />
          <circle cx="160" cy="160" r="80" stroke="var(--gold-primary)" strokeOpacity="0.28" strokeWidth="1.2" strokeDasharray="4 5" />
          <circle cx="160" cy="160" r="52" stroke="var(--gold-vivid)" strokeOpacity="0.52" strokeWidth="1.5" />
          <circle cx="160" cy="160" r="10" stroke="var(--gold-bright)" strokeOpacity="0.8" strokeWidth="1.8" />
          <circle cx="160" cy="160" r="3.5" fill="var(--gold-bright)" />
          {RASHI_SPOKES.map((s, idx) => (
            <line
              key={`r-${idx}`}
              x1={s.x1}
              y1={s.y1}
              x2={s.x2}
              y2={s.y2}
              stroke="var(--gold-primary)"
              strokeOpacity="0.24"
              strokeWidth="1"
            />
          ))}
          {NAKSHATRA_TICKS.map((t, idx) => (
            <line
              key={`n-${idx}`}
              x1={t.x1}
              y1={t.y1}
              x2={t.x2}
              y2={t.y2}
              stroke="var(--gold-bright)"
              strokeOpacity="0.58"
              strokeWidth="1.5"
            />
          ))}
          <circle cx="248" cy="96" r="5.5" fill="var(--gold-vivid)" />
          <circle cx="76" cy="212" r="4.5" fill="var(--gold-primary)" />
          <circle cx="222" cy="238" r="4" fill="var(--gold-bright)" />
        </svg>
      </div>
    </section>
  );
};
