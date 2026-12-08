"use client";

import React from "react";
import { ChartData, KpPlanetEntry, KpCuspEntry } from "@/lib/types";

interface KpViewProps {
  chart: ChartData;
}

function toArray<T extends Record<string, unknown>>(
  input: T[] | Record<string, T> | undefined,
  keyField: string,
): T[] {
  if (!input) return [];
  if (Array.isArray(input)) return input;
  return Object.entries(input).map(([k, v]) => ({
    ...v,
    [keyField]: (v as Record<string, unknown>)[keyField] ?? k,
  }));
}

export const KpView: React.FC<KpViewProps> = ({ chart }) => {
  const kp = chart.kp;
  const planetRows = toArray<KpPlanetEntry>(kp?.planets, "planet");
  const cuspRows = toArray<KpCuspEntry>(kp?.cusps, "house");

  if (!kp || (planetRows.length === 0 && cuspRows.length === 0)) {
    return (
      <div className="card" style={{ padding: "var(--space-6)", color: "var(--text-mid)", fontSize: "var(--type-small)" }}>
        Krishnamurti Paddhati (KP) sub-lord data is not available for this chart.
      </div>
    );
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-4)" }}>
      {planetRows.length > 0 && (
        <div className="card" style={{ overflow: "hidden" }}>
          <div style={{ padding: "var(--space-4) var(--space-5)", borderBottom: "1px solid var(--border-subtle)" }}>
            <h3 className="serif-section" style={{ margin: 0, fontSize: "var(--type-heading)", color: "var(--gold-vivid)" }}>
              KP Planetary Sub-Lords
            </h3>
            <p style={{ margin: "2px 0 0", fontSize: "var(--type-micro)", color: "var(--text-mid)" }}>
              Sign Lord, Nakshatra Star Lord, and Sub-Lord for each planet
            </p>
          </div>
          <div style={{ overflowX: "auto" }}>
            <table style={{ width: "100%", borderCollapse: "collapse", fontSize: "var(--type-small)" }}>
              <thead>
                <tr
                  style={{
                    borderBottom: "1px solid var(--border-subtle)",
                    background: "var(--bg-elevated)",
                    color: "var(--text-mid)",
                    fontSize: "var(--type-micro)",
                    textTransform: "uppercase",
                    letterSpacing: "0.06em",
                  }}
                >
                  <th style={{ padding: "10px 14px", textAlign: "left", fontWeight: 600 }}>Planet</th>
                  <th style={{ padding: "10px 12px", textAlign: "left", fontWeight: 600 }}>Sign</th>
                  <th style={{ padding: "10px 12px", textAlign: "left", fontWeight: 600 }}>Sign Lord</th>
                  <th style={{ padding: "10px 12px", textAlign: "left", fontWeight: 600 }}>Nakshatra</th>
                  <th style={{ padding: "10px 12px", textAlign: "left", fontWeight: 600 }}>Star Lord</th>
                  <th style={{ padding: "10px 14px", textAlign: "left", fontWeight: 600 }}>Sub Lord</th>
                </tr>
              </thead>
              <tbody>
                {planetRows.map((row, idx) => (
                  <tr key={String(row.planet ?? idx)} style={{ borderBottom: "1px solid var(--border-subtle)" }}>
                    <td style={{ padding: "10px 14px", fontWeight: 600, color: "var(--text-high)" }}>{row.planet ?? "-"}</td>
                    <td style={{ padding: "10px 12px", color: "var(--text-mid)" }}>{row.sign ?? "-"}</td>
                    <td style={{ padding: "10px 12px", color: "var(--text-mid)" }}>{row.sign_lord ?? "-"}</td>
                    <td style={{ padding: "10px 12px", color: "var(--text-mid)" }}>{row.nakshatra ?? "-"}</td>
                    <td style={{ padding: "10px 12px", color: "var(--text-high)" }}>{String(row.star_lord ?? row.nakshatra_lord ?? "-")}</td>
                    <td style={{ padding: "10px 14px", fontWeight: 700, color: "var(--gold-vivid)" }}>{row.sub_lord ?? "-"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {cuspRows.length > 0 && (
        <div className="card" style={{ overflow: "hidden" }}>
          <div style={{ padding: "var(--space-4) var(--space-5)", borderBottom: "1px solid var(--border-subtle)" }}>
            <h3 className="serif-section" style={{ margin: 0, fontSize: "var(--type-heading)", color: "var(--gold-vivid)" }}>
              KP House Cusps
            </h3>
            <p style={{ margin: "2px 0 0", fontSize: "var(--type-micro)", color: "var(--text-mid)" }}>
              Placidus/KP cusp degrees with Sign, Star, and Sub-Lords
            </p>
          </div>
          <div style={{ overflowX: "auto" }}>
            <table style={{ width: "100%", borderCollapse: "collapse", fontSize: "var(--type-small)" }}>
              <thead>
                <tr
                  style={{
                    borderBottom: "1px solid var(--border-subtle)",
                    background: "var(--bg-elevated)",
                    color: "var(--text-mid)",
                    fontSize: "var(--type-micro)",
                    textTransform: "uppercase",
                    letterSpacing: "0.06em",
                  }}
                >
                  <th style={{ padding: "10px 14px", textAlign: "left", fontWeight: 600 }}>House</th>
                  <th style={{ padding: "10px 12px", textAlign: "left", fontWeight: 600 }}>Sign</th>
                  <th style={{ padding: "10px 12px", textAlign: "left", fontWeight: 600 }}>Sign Lord</th>
                  <th style={{ padding: "10px 12px", textAlign: "left", fontWeight: 600 }}>Star Lord</th>
                  <th style={{ padding: "10px 14px", textAlign: "left", fontWeight: 600 }}>Sub Lord</th>
                </tr>
              </thead>
              <tbody>
                {cuspRows.map((row, idx) => (
                  <tr key={String(row.house ?? idx)} style={{ borderBottom: "1px solid var(--border-subtle)" }}>
                    <td className="data-mono" style={{ padding: "10px 14px", fontWeight: 600, color: "var(--text-high)" }}>
                      {row.house ?? idx + 1}
                    </td>
                    <td style={{ padding: "10px 12px", color: "var(--text-mid)" }}>{row.sign ?? "-"}</td>
                    <td style={{ padding: "10px 12px", color: "var(--text-mid)" }}>{row.sign_lord ?? "-"}</td>
                    <td style={{ padding: "10px 12px", color: "var(--text-high)" }}>{String(row.star_lord ?? row.nakshatra_lord ?? "-")}</td>
                    <td style={{ padding: "10px 14px", fontWeight: 700, color: "var(--gold-vivid)" }}>{row.sub_lord ?? "-"}</td>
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
