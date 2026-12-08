"use client";

import React from "react";
import { BirthDataInput, ChartData } from "@/lib/types";
import { NorthIndianChart } from "@/components/NorthIndianChart";
import { useLanguage } from "@/context/LanguageContext";

interface Props {
  chart: ChartData;
  birth: BirthDataInput;
}

export const CheenaPrintView: React.FC<Props> = ({ chart, birth }) => {
  const { t, lang, num, deg } = useLanguage();
  const isNe = lang === "ne";

  return (
    <div
      className="cheena-print-only"
      style={{
        padding: "24px",
        color: "#111827",
        background: "#ffffff",
        fontFamily: "var(--font-sans)",
      }}
    >
      {/* Traditional Patrika Header */}
      <div
        style={{
          borderBottom: "2px solid #92400e",
          paddingBottom: "12px",
          marginBottom: "16px",
          textAlign: "center",
        }}
      >
        <div style={{ fontSize: "11px", letterSpacing: "0.14em", color: "#9a3412", textTransform: "uppercase" }}>
          ◆ {t.cheena.subtitle} ◆
        </div>
        <h1 style={{ margin: "4px 0", fontSize: "24px", fontWeight: 700, fontFamily: "var(--font-serif)", color: "#78350f" }}>
          {t.cheena.title}
        </h1>
        <div style={{ fontSize: "12px", color: "#4b5563" }}>
          {birth.place_name || `${birth.latitude.toFixed(2)}, ${birth.longitude.toFixed(2)}`} ·{" "}
          {num(`${birth.year}-${String(birth.month).padStart(2, "0")}-${String(birth.day).padStart(2, "0")}`)}{" "}
          {num(`${String(birth.hour).padStart(2, "0")}:${String(birth.minute).padStart(2, "0")}`)} ({birth.timezone}) ·{" "}
          {isNe ? "लग्न" : "Lagna"}: {chart.ascendant.sign} ({deg(chart.ascendant.degree_in_sign)})
        </div>
      </div>

      {/* D1 & D9 Side-by-Side Charts */}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "20px", marginBottom: "20px" }}>
        <div>
          <h3 style={{ margin: "0 0 8px", fontSize: "14px", color: "#78350f", textAlign: "center" }}>
            {t.cheena.lagnaChart}
          </h3>
          <NorthIndianChart chart={chart} varga="D1" size={280} />
        </div>
        <div>
          <h3 style={{ margin: "0 0 8px", fontSize: "14px", color: "#78350f", textAlign: "center" }}>
            {t.cheena.navamshaChart}
          </h3>
          <NorthIndianChart chart={chart} varga="D9" size={280} />
        </div>
      </div>

      {/* Planetary Longitudes Table */}
      <h3 style={{ margin: "0 0 8px", fontSize: "14px", color: "#78350f", borderBottom: "1px solid #d1d5db", paddingBottom: "4px" }}>
        {t.cheena.planetaryTable}
      </h3>
      <table style={{ width: "100%", borderCollapse: "collapse", fontSize: "11.5px", marginBottom: "18px" }}>
        <thead>
          <tr style={{ borderBottom: "1px solid #9ca3af", textAlign: "left" }}>
            <th style={{ padding: "5px 4px" }}>{isNe ? "ग्रह" : "Planet"}</th>
            <th style={{ padding: "5px 4px" }}>{t.common.sign}</th>
            <th style={{ padding: "5px 4px" }}>{t.common.degrees}</th>
            <th style={{ padding: "5px 4px" }}>{isNe ? "नक्षत्र" : "Nakshatra"}</th>
            <th style={{ padding: "5px 4px" }}>{t.common.house}</th>
          </tr>
        </thead>
        <tbody>
          {[...chart.planets, chart.rahu, chart.ketu].filter(Boolean).map((p) => (
            <tr key={p.name} style={{ borderBottom: "1px solid #e5e7eb" }}>
              <td style={{ padding: "4px" }}>
                {isNe ? t.planets.names[p.name as keyof typeof t.planets.names] || p.name : p.name}
                {p.retrograde ? (isNe ? " (वक्री)" : " (R)") : ""}
              </td>
              <td style={{ padding: "4px" }}>
                {isNe ? t.zodiac.signs[p.sign as keyof typeof t.zodiac.signs] || p.sign : p.sign}
              </td>
              <td style={{ padding: "4px", fontVariantNumeric: "tabular-nums" }}>
                {deg(p.degree_in_sign)}
              </td>
              <td style={{ padding: "4px" }}>
                {p.nakshatra ? `${p.nakshatra}${p.pada ? ` (${num(p.pada)})` : ""}` : "-"}
              </td>
              <td style={{ padding: "4px", fontVariantNumeric: "tabular-nums" }}>{num(p.house)}</td>
            </tr>
          ))}
        </tbody>
      </table>

      {/* Active Dasha Summary */}
      {chart.dashas?.current_md && (
        <div style={{ border: "1px solid #d97706", padding: "10px 12px", borderRadius: "6px", marginBottom: "14px", fontSize: "12px" }}>
          <strong style={{ color: "#78350f" }}>{t.cheena.activeDashas}: </strong>
          <span>
            {chart.dashas.current_md.lord} ({num(chart.dashas.current_md.start.slice(0, 10))} → {num(chart.dashas.current_md.end.slice(0, 10))})
            {chart.dashas.current_ad ? ` · ${chart.dashas.current_ad.lord}` : ""}
          </span>
        </div>
      )}

      <div style={{ fontSize: "10px", color: "#6b7280", textAlign: "center", marginTop: "12px" }}>
        {t.cheena.generatedBy}
      </div>
    </div>
  );
};
