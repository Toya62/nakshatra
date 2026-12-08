"use client";

import React from "react";
import { ChartData, KpPlanetEntry, KpCuspEntry } from "@/lib/types";
import { Eyebrow, ProPreviewBanner } from "@/ui";
import { useAuth } from "@/context/AuthContext";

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
  const { user } = useAuth();
  const isPro = user?.tier === "pro";
  const kp = chart.kp;
  const rawPlanets = (kp?.planets ?? kp?.designations) as
    | KpPlanetEntry[]
    | Record<string, KpPlanetEntry>
    | undefined;
  const allPlanetRows = toArray<KpPlanetEntry>(rawPlanets, "planet");
  const planetRows = isPro ? allPlanetRows : allPlanetRows.slice(0, 3);
  const allCuspRows = toArray<KpCuspEntry>(kp?.cusps, "house");
  const cuspRows = isPro ? allCuspRows : allCuspRows.slice(0, 3);
  const significators = (kp?.significators ?? {}) as Record<string, number[]>;
  const cuspSubLords = (kp?.cusp_sub_lords ?? {}) as Record<string, string>;

  if (!kp || (planetRows.length === 0 && cuspRows.length === 0)) {
    return (
      <div className="card" style={{ padding: "var(--space-6)", color: "var(--text-mid)", fontSize: "var(--type-small)" }}>
        Krishnamurti Paddhati (KP) sub-lord data is not available for this chart.
      </div>
    );
  }

  return (
    <div className="view-stack">
      {planetRows.length > 0 && (
        <div className="card" style={{ overflow: "hidden" }}>
          <div className="view-header" style={{ padding: "var(--space-4) var(--space-5)" }}>
            <Eyebrow>Krishnamurti Paddhati</Eyebrow>
            <h3 className="serif-section view-title" style={{ marginTop: "4px" }}>
              KP Planetary Sub-Lords
            </h3>
            <p className="view-subtitle">
              Sign Lord, Nakshatra Star Lord, and Sub-Lord for each planet
              {kp.house_system ? ` · ${String(kp.house_system)} cusps` : ""}
            </p>
          </div>
          <div className="data-table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Planet</th>
                  <th>Sign</th>
                  <th>Sign Lord</th>
                  <th>Nakshatra</th>
                  <th>Star Lord</th>
                  <th>Sub Lord</th>
                </tr>
              </thead>
              <tbody>
                {planetRows.map((row, idx) => (
                  <tr key={String(row.planet ?? idx)}>
                    <td style={{ fontWeight: 600, color: "var(--text-high)" }}>{row.planet ?? "-"}</td>
                    <td>{row.sign ?? "-"}</td>
                    <td>{row.sign_lord ?? "-"}</td>
                    <td>{row.nakshatra ?? "-"}</td>
                    <td style={{ color: "var(--text-high)" }}>{String(row.star_lord ?? row.nakshatra_lord ?? "-")}</td>
                    <td style={{ fontWeight: 700, color: "var(--accent)" }}>{row.sub_lord ?? "-"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {cuspRows.length > 0 && (
        <div className="card" style={{ overflow: "hidden" }}>
          <div className="view-header" style={{ padding: "var(--space-4) var(--space-5)" }}>
            <Eyebrow>Placidus Cusps</Eyebrow>
            <h3 className="serif-section view-title" style={{ marginTop: "4px" }}>
              KP House Cusps
            </h3>
            <p className="view-subtitle">
              Placidus/KP cusp degrees with Sign, Star, and Sub-Lords
            </p>
          </div>
          <div className="data-table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>House</th>
                  <th>Sign</th>
                  <th>Sign Lord</th>
                  <th>Star Lord</th>
                  <th>Sub Lord</th>
                </tr>
              </thead>
              <tbody>
                {cuspRows.map((row, idx) => (
                  <tr key={String(row.house ?? idx)}>
                    <td className="data-mono" style={{ fontWeight: 600, color: "var(--text-high)" }}>
                      {row.house ?? idx + 1}
                    </td>
                    <td>{row.sign ?? "-"}</td>
                    <td>{row.sign_lord ?? "-"}</td>
                    <td style={{ color: "var(--text-high)" }}>{String(row.star_lord ?? row.nakshatra_lord ?? "-")}</td>
                    <td style={{ fontWeight: 700, color: "var(--accent)" }}>
                      {row.sub_lord ?? cuspSubLords[String(row.house ?? idx + 1)] ?? "-"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {Object.keys(significators).length > 0 && (
        <div className="card" style={{ overflow: "hidden" }}>
          <div className="view-header" style={{ padding: "var(--space-4) var(--space-5)" }}>
            <Eyebrow>House Significators</Eyebrow>
            <h3 className="serif-section view-title" style={{ marginTop: "4px" }}>
              KP Planetary Significators
            </h3>
            <p className="view-subtitle">
              Houses signified by each graha via occupancy, ownership, and star-lordship
            </p>
          </div>
          <div className="data-table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Planet</th>
                  <th>Signified Houses</th>
                </tr>
              </thead>
              <tbody>
                {(isPro ? Object.entries(significators) : Object.entries(significators).slice(0, 3)).map(([planet, houses]) => (
                  <tr key={planet}>
                    <td style={{ fontWeight: 600, color: "var(--text-high)" }}>{planet}</td>
                    <td className="data-mono">
                      {Array.isArray(houses) && houses.length > 0 ? houses.map((h) => `H${h}`).join(", ") : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {!isPro && (
            <ProPreviewBanner featureName="KP Significators & Cusps" />
          )}
        </div>
      )}
    </div>
  );
};
