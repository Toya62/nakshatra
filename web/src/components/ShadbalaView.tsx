"use client";

import React from "react";
import { ChartData, ShadbalaPlanetEntry } from "@/lib/types";
import { useAuth } from "@/context/AuthContext";
import { ProPreviewBanner } from "@/ui";

interface ShadbalaViewProps {
  chart: ChartData;
}

function normalizeShadbalaRows(
  shadbala: ChartData["shadbala"],
): Array<{ name: string; entry: ShadbalaPlanetEntry }> {
  if (!shadbala) return [];
  if (Array.isArray(shadbala)) {
    return shadbala.map((entry, idx) => ({
      name: String(entry.planet ?? `Planet ${idx + 1}`),
      entry,
    }));
  }
  return Object.entries(shadbala).map(([name, entry]) => ({
    name: String(entry?.planet ?? name),
    entry: entry ?? {},
  }));
}

function fmtNum(val: unknown): string {
  if (typeof val !== "number" || Number.isNaN(val)) return "-";
  return val.toFixed(2);
}

export const ShadbalaView: React.FC<ShadbalaViewProps> = ({ chart }) => {
  const { user } = useAuth();
  const isPro = user?.tier === "pro";
  const allRows = normalizeShadbalaRows(chart.shadbala);
  const rows = isPro ? allRows : allRows.slice(0, 3);

  if (rows.length === 0) {
    return (
      <div className="card" style={{ padding: "var(--space-6)", color: "var(--text-mid)", fontSize: "var(--type-small)" }}>
        Shadbala strength data is not available for this chart.
      </div>
    );
  }

  return (
    <div className="card" style={{ overflow: "hidden" }}>
      <div
        style={{
          padding: "var(--space-4) var(--space-5)",
          borderBottom: "1px solid var(--border-subtle)",
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          flexWrap: "wrap",
          gap: "var(--space-2)",
        }}
      >
        <div>
          <h3 className="serif-section" style={{ margin: 0, fontSize: "var(--type-heading)", color: "var(--gold-vivid)" }}>
            Shadbala (Six-Fold Planetary Strength)
          </h3>
          <p style={{ margin: "2px 0 0", fontSize: "var(--type-micro)", color: "var(--text-mid)" }}>
            Sthana, Dig, Kala, Cheshta, Naisargika, and Drik Bala in Shashtiamsas and Rupas
          </p>
        </div>
        <span className="badge badge-gold">D1 · Rasi</span>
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
              <th style={{ padding: "10px 10px", textAlign: "right", fontWeight: 600 }}>Sthana</th>
              <th style={{ padding: "10px 10px", textAlign: "right", fontWeight: 600 }}>Dig</th>
              <th style={{ padding: "10px 10px", textAlign: "right", fontWeight: 600 }}>Kala</th>
              <th style={{ padding: "10px 10px", textAlign: "right", fontWeight: 600 }}>Cheshta</th>
              <th style={{ padding: "10px 10px", textAlign: "right", fontWeight: 600 }}>Naisargika</th>
              <th style={{ padding: "10px 10px", textAlign: "right", fontWeight: 600 }}>Drik</th>
              <th style={{ padding: "10px 10px", textAlign: "right", fontWeight: 600 }}>Total (Rupas)</th>
              <th style={{ padding: "10px 10px", textAlign: "right", fontWeight: 600 }}>Required</th>
              <th style={{ padding: "10px 14px", textAlign: "right", fontWeight: 600 }}>Status</th>
            </tr>
          </thead>
          <tbody>
            {rows.map(({ name, entry }) => {
              const rupas = typeof entry.total_rupas === "number" ? entry.total_rupas : null;
              const req = typeof entry.required_rupas === "number" ? entry.required_rupas : null;
              const isStrong =
                typeof entry.is_strong === "boolean"
                  ? entry.is_strong
                  : rupas !== null && req !== null
                    ? rupas >= req
                    : null;

              return (
                <tr key={name} style={{ borderBottom: "1px solid var(--border-subtle)" }}>
                  <td style={{ padding: "10px 14px", fontWeight: 600, color: "var(--text-high)" }}>{name}</td>
                  <td className="data-mono" style={{ padding: "10px 10px", textAlign: "right", color: "var(--text-mid)" }}>
                    {fmtNum(entry.sthana_bala)}
                  </td>
                  <td className="data-mono" style={{ padding: "10px 10px", textAlign: "right", color: "var(--text-mid)" }}>
                    {fmtNum(entry.dig_bala)}
                  </td>
                  <td className="data-mono" style={{ padding: "10px 10px", textAlign: "right", color: "var(--text-mid)" }}>
                    {fmtNum(entry.kala_bala)}
                  </td>
                  <td className="data-mono" style={{ padding: "10px 10px", textAlign: "right", color: "var(--text-mid)" }}>
                    {fmtNum(entry.cheshta_bala)}
                  </td>
                  <td className="data-mono" style={{ padding: "10px 10px", textAlign: "right", color: "var(--text-mid)" }}>
                    {fmtNum(entry.naisargika_bala)}
                  </td>
                  <td className="data-mono" style={{ padding: "10px 10px", textAlign: "right", color: "var(--text-mid)" }}>
                    {fmtNum(entry.drik_bala)}
                  </td>
                  <td className="data-mono" style={{ padding: "10px 10px", textAlign: "right", fontWeight: 700, color: "var(--text-high)" }}>
                    {fmtNum(rupas ?? entry.total_shashtiamsas)}
                  </td>
                  <td className="data-mono" style={{ padding: "10px 10px", textAlign: "right", color: "var(--text-mid)" }}>
                    {fmtNum(req)}
                  </td>
                  <td style={{ padding: "10px 14px", textAlign: "right" }}>
                    {isStrong === null ? (
                      <span style={{ color: "var(--text-low)" }}>-</span>
                    ) : isStrong ? (
                      <span className="badge badge-emerald">Strong</span>
                    ) : (
                      <span className="badge badge-amber">Weak</span>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {!isPro && allRows.length > 3 && (
        <ProPreviewBanner featureName="Shadbala" />
      )}
    </div>
  );
};
