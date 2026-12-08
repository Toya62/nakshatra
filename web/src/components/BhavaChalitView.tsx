"use client";

import React from "react";
import { ChartData } from "@/lib/types";
import { Eyebrow } from "@/ui";
import { useLanguage } from "@/context/LanguageContext";

interface BhavaChalitEntry {
  planet: string;
  longitude: number;
  rasi_sign: string;
  rasi_house: number;
  chalit_house: number;
  shifted: boolean;
}

interface Props {
  chart: ChartData;
}

export const BhavaChalitView: React.FC<Props> = ({ chart }) => {
  const { lang, num } = useLanguage();
  const isNe = lang === "ne";

  const entries = Array.isArray(chart.bhava_chalit)
    ? (chart.bhava_chalit as BhavaChalitEntry[])
    : [];
  const aspects = Array.isArray(chart.vedic_aspects) ? chart.vedic_aspects : [];

  return (
    <div className="view-stack">
      <div className="card" style={{ overflow: "hidden" }}>
        <div className="view-header" style={{ padding: "var(--space-4) var(--space-5)" }}>
          <Eyebrow>{isNe ? "भाव चलित" : "Bhava Chalit (Placidus)"}</Eyebrow>
          <h3 className="serif-section view-title" style={{ marginTop: "4px" }}>
            {isNe ? "भाव चलित ग्रह स्थिति" : "Bhava Chalit House Shifts"}
          </h3>
          <p className="view-subtitle">
            {isNe
              ? "राशि कुण्डली (Whole Sign) र भाव चलित बीच ग्रहको भाव परिवर्तन।"
              : "Compares each planet's Rasi house against its Placidus Bhava Chalit cusp house."}
          </p>
        </div>
        {entries.length === 0 ? (
          <div style={{ padding: "var(--space-5)", color: "var(--text-mid)", fontSize: "var(--type-small)" }}>
            Bhava Chalit data is not available for this chart.
          </div>
        ) : (
          <div className="data-table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>{isNe ? "ग्रह" : "Planet"}</th>
                  <th>{isNe ? "राशि" : "Rasi"}</th>
                  <th>{isNe ? "अंश" : "Longitude"}</th>
                  <th>{isNe ? "राशि भाव" : "Rasi House"}</th>
                  <th>{isNe ? "चलित भाव" : "Chalit House"}</th>
                  <th>{isNe ? "स्थिति" : "Shift"}</th>
                </tr>
              </thead>
              <tbody>
                {entries.map((row) => (
                  <tr key={row.planet}>
                    <td style={{ fontWeight: 600, color: "var(--text-high)" }}>{row.planet}</td>
                    <td>{row.rasi_sign}</td>
                    <td className="data-mono">{num(row.longitude.toFixed(2))}°</td>
                    <td className="data-mono">H{num(row.rasi_house)}</td>
                    <td className="data-mono" style={{ fontWeight: 700, color: row.shifted ? "var(--accent)" : "var(--text-high)" }}>
                      H{num(row.chalit_house)}
                    </td>
                    <td>
                      {row.shifted ? (
                        <span className="badge badge-amber">{isNe ? "परिवर्तित" : "Shifted"}</span>
                      ) : (
                        <span className="badge badge-emerald">{isNe ? "स्थिर" : "Same"}</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {aspects.length > 0 && (
        <div className="card" style={{ overflow: "hidden" }}>
          <div className="view-header" style={{ padding: "var(--space-4) var(--space-5)" }}>
            <Eyebrow>{isNe ? "ग्रह दृष्टि" : "Vedic Drishti"}</Eyebrow>
            <h3 className="serif-section view-title" style={{ marginTop: "4px" }}>
              {isNe ? "पाराशरी ग्रह दृष्टि" : "Parashari Planetary Aspects"}
            </h3>
            <p className="view-subtitle">
              {isNe
                ? "पूर्ण र विशेष दृष्टि (शनि ३/१०, गुरु ५/९, मङ्गल ४/८)।"
                : "Full 7th and special planetary aspects (Mars 4/8, Jupiter 5/9, Saturn 3/10)."}
            </p>
          </div>
          <div className="data-table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>{isNe ? "दृष्टि दिने" : "Aspecting"}</th>
                  <th>{isNe ? "दृष्टि" : "Aspect"}</th>
                  <th>{isNe ? "लक्षित ग्रह" : "Aspected Planet"}</th>
                  <th>{isNe ? "लक्षित भाव" : "House"}</th>
                </tr>
              </thead>
              <tbody>
                {aspects.slice(0, 24).map((a, idx) => (
                  <tr key={`${a.planet}-${a.target_house}-${idx}`}>
                    <td style={{ fontWeight: 600, color: "var(--text-high)" }}>
                      {a.planet} (H{num(a.source_house)})
                    </td>
                    <td><span className="badge badge-gold">{a.aspect_type}</span></td>
                    <td style={{ color: "var(--text-high)" }}>
                      {Array.isArray(a.aspected_planets) && a.aspected_planets.length > 0
                        ? a.aspected_planets.join(", ")
                        : a.target_sign || "-"}
                    </td>
                    <td className="data-mono">H{num(a.target_house)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
