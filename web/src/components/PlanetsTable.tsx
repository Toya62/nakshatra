"use client";

import React, { useMemo, useState } from "react";
import { ChartData } from "@/lib/types";
import { getVargaPositions, VARGA_SHORT_NAMES } from "@/lib/varga";
import {
  fetchDoshas,
  fetchExtendedDashas,
  fetchSpecialLagnas,
  fetchVarshaphal,
} from "@/lib/api";
import { buildFormattedChartExport } from "@/lib/exportChartJson";
import { Download, Table } from "lucide-react";
import { useLanguage } from "@/context/LanguageContext";

interface Props {
  chart: ChartData;
  /** Selected divisional chart, e.g. "D1" or "D9". The table follows it. */
  varga?: string;
}

// Classical benefic / malefic classification
const BENEFICS  = new Set(["Jupiter", "Venus", "Moon", "Mercury"]);
const MALEFICS  = new Set(["Sun", "Mars", "Saturn", "Rahu", "Ketu"]);

function planetColor(name: string, isAsc: boolean): string {
  if (isAsc) return "var(--graha-asc, var(--gold-bright))";
  if (BENEFICS.has(name))  return "var(--emerald, #6ee7b7)";
  if (MALEFICS.has(name))  return "var(--rose, #fda4af)";
  return "var(--text-high)";
}

export const PlanetsTable: React.FC<Props> = ({ chart, varga = "D1" }) => {
  const { t, lang, num } = useLanguage();
  const [exporting, setExporting] = useState(false);
  const vKey = varga.toUpperCase();

  // Rows follow the selected divisional: sign/house from the backend varga
  // map, degree/nakshatra/pada derived in lib/varga. D1 is unchanged.
  const bodies = useMemo(
    () =>
      getVargaPositions(chart, vKey).map((b) => ({
        name: b.name,
        sign: b.sign,
        degree: b.degreeInSign,
        nakshatra: b.nakshatra,
        pada: b.pada,
        lord: b.nakshatraLord,
        house: b.house,
        retrograde: b.retrograde,
        isAsc: b.isAsc,
      })),
    [chart, vKey],
  );

  const handleDownloadJSON = async () => {
    if (exporting) return;
    setExporting(true);
    try {
      const birth = chart.birth;
      const [extRes, doshasRes, lagnasRes, varshaRes] = await Promise.allSettled([
        fetchExtendedDashas(birth),
        fetchDoshas(birth),
        fetchSpecialLagnas(birth),
        fetchVarshaphal(birth),
      ]);
      const payload = buildFormattedChartExport(chart, {
        extendedDashas: extRes.status === "fulfilled" ? extRes.value : null,
        doshas: doshasRes.status === "fulfilled" ? doshasRes.value : null,
        specialLagnas: lagnasRes.status === "fulfilled" ? lagnasRes.value : null,
        varshaphal: varshaRes.status === "fulfilled" ? varshaRes.value : null,
      });
      const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      const dateSlug = `${birth.year}-${String(birth.month).padStart(2, "0")}-${String(birth.day).padStart(2, "0")}`;
      a.download = `nakshatra_chart_${dateSlug}.json`;
      // The anchor must be in the document for the download to start in
      // Safari/WebKit; a detached anchor click is silently ignored there.
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    } catch (err) {
      // Previously this failed silently (try/finally only): a broken export
      // just flipped the button back to "JSON" with no download and no clue.
      console.error("Failed to download chart JSON:", err);
    } finally {
      setExporting(false);
    }
  };

  return (
    <div className="card" style={{ padding: "var(--space-5)" }}>
      {/* Header */}
      <div className="section-header">
        <h4 className="section-title" style={{ fontSize: "var(--type-heading)" }}>
          <Table size={15} color="var(--gold-vivid)" aria-hidden="true" />
          {lang === "ne" ? "ग्रह स्थिति तालिका" : "Planetary Ephemeris"}
          <span
            className="badge badge-gold"
            style={{ fontSize: "var(--type-micro)", marginLeft: "var(--space-2)" }}
          >
            {lang === "ne" ? "निरयण" : "Nirayana"}
          </span>
          <span
            className="badge badge-cyan"
            style={{ fontSize: "var(--type-micro)", marginLeft: "var(--space-1)" }}
            title={vKey === "D1" ? undefined : "Divisional positions follow the selector above"}
          >
            {vKey} · {VARGA_SHORT_NAMES[vKey] || vKey}
          </span>
        </h4>
        <button
          onClick={handleDownloadJSON}
          disabled={exporting}
          className="btn-ghost"
          style={{ fontSize: "var(--type-label)", padding: "5px 10px" }}
          title="Download complete formatted chart as JSON"
        >
          <Download size={13} aria-hidden="true" />
          {exporting ? (lang === "ne" ? "निर्यात..." : "Exporting...") : "JSON"}
        </button>
      </div>

      {/* Table — no fixed min-width: the 8 columns fit the data rail without
          a horizontal scrollbar. Nakshatra wraps; padding is compact. */}
      <div style={{ overflowX: "auto", WebkitOverflowScrolling: "touch" }}>
        <table
          style={{
            width: "100%",
            borderCollapse: "collapse",
            fontSize: "var(--type-label)",
            textAlign: "left",
          }}
          aria-label="Planetary positions"
        >
          <thead>
            <tr
              style={{
                borderBottom: "1px solid var(--gold-border)",
                color: "var(--text-low)",
                fontSize: "var(--type-micro)",
                letterSpacing: "0.06em",
                textTransform: "uppercase",
              }}
            >
              {(lang === "ne"
                ? ["ग्रह", "राशि", "अंश", "भाव", "नक्षत्र", "पाद", "स्वामी", "गति"]
                : ["Graha", "Rasi", "Degree", "Bhava", "Nakshatra", "Pada", "Lord", "Motion"]
              ).map((h) => (
                <th key={h} style={{ padding: "8px 6px 10px", fontWeight: 600 }}>
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {bodies.map((b, idx) => {
              const even = idx % 2 === 0;
              return (
                <tr
                  key={`${b.name}-${idx}`}
                  style={{
                    borderBottom: "1px solid var(--border-subtle)",
                    background: b.isAsc
                      ? "linear-gradient(90deg, var(--gold-dim) 0%, transparent 100%)"
                      : even
                      ? "var(--bg-subtle)"
                      : "transparent",
                    transition: "background 0.15s",
                  }}
                >
                  {/* Graha */}
                  <td
                    style={{
                      padding: "7px 6px",
                      fontWeight: 600,
                      color: planetColor(b.name, b.isAsc),
                      whiteSpace: "nowrap",
                    }}
                  >
                    {lang === "ne" ? (t.planets.names[b.name.replace(/ \(.*\)/, "") as keyof typeof t.planets.names] || b.name) : b.name}
                  </td>

                  {/* Sign */}
                  <td style={{ padding: "7px 6px" }}>
                    <span
                      className="chip"
                      style={{
                        fontSize: "var(--type-micro)",
                        padding: "2px 7px",
                        background: "var(--bg-subtle)",
                        borderColor: "var(--border-subtle)",
                        color: "var(--text-high)",
                        cursor: "default",
                      }}
                    >
                      {lang === "ne" ? (t.zodiac.signs[b.sign as keyof typeof t.zodiac.signs] || b.sign) : b.sign}
                    </span>
                  </td>

                  {/* Degree */}
                  <td
                    className="data-mono"
                    style={{ padding: "7px 6px", color: "var(--text-mid)", whiteSpace: "nowrap" }}
                  >
                    {num(b.degree.toFixed(2))}°
                  </td>

                  {/* House */}
                  <td
                    style={{
                      padding: "7px 6px",
                      fontWeight: 600,
                      color: "var(--text-high)",
                      fontFamily: "var(--font-mono)",
                      fontSize: "var(--type-data)",
                      whiteSpace: "nowrap",
                    }}
                  >
                    {lang === "ne" ? `भाव ${num(b.house)}` : `H${b.house}`}
                  </td>

                  {/* Nakshatra — wraps instead of forcing the table wider */}
                  <td style={{ padding: "7px 6px", color: "var(--text-high)", lineHeight: 1.3 }}>
                    {lang === "ne" ? (t.nakshatras[b.nakshatra as keyof typeof t.nakshatras] || b.nakshatra) : b.nakshatra}
                  </td>

                  {/* Pada */}
                  <td
                    className="data-mono"
                    style={{ padding: "7px 6px", color: "var(--text-mid)" }}
                  >
                    {num(b.pada)}
                  </td>

                  {/* Lord */}
                  <td style={{ padding: "7px 6px", color: "var(--text-mid)", whiteSpace: "nowrap" }}>
                    {lang === "ne" ? (t.planets.names[b.lord as keyof typeof t.planets.names] || b.lord) : b.lord}
                  </td>

                  {/* Motion */}
                  <td style={{ padding: "7px 6px", whiteSpace: "nowrap" }}>
                    <div style={{ display: "inline-flex", alignItems: "center", gap: "4px", flexWrap: "wrap" }}>
                      {b.name === "Ascendant" ? (
                        <span style={{ color: "var(--text-low)" }}>—</span>
                      ) : b.name === "Rahu" || b.name === "Ketu" ? (
                        <span className="badge badge-gold">{lang === "ne" ? "सदैव वक्री" : "Always Retro"}</span>
                      ) : b.retrograde ? (
                        <span className="badge badge-rose">{lang === "ne" ? "℞ वक्री" : "℞ Retro"}</span>
                      ) : (
                        <span className="badge badge-emerald">{lang === "ne" ? "मार्गी" : "Direct"}</span>
                      )}
                      {(() => {
                        const rawPlanet = !b.isAsc ? chart.planets.find((p) => p.name === b.name) : undefined;
                        if (!rawPlanet?.combust) return null;
                        return (
                          <span
                            className="badge badge-amber"
                            title={
                              typeof rawPlanet.combustion_orb_deg === "number"
                                ? `Combust (${rawPlanet.combustion_orb_deg.toFixed(1)} deg from Sun)`
                                : "Combust (Asta)"
                            }
                          >
                            {lang === "ne" ? "अस्त" : "Combust"}
                          </span>
                        );
                      })()}
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
};
