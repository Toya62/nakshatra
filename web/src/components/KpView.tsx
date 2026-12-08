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
      <div className="rounded-lg border border-border bg-card p-6 text-sm text-muted-foreground">
        Krishnamurti Paddhati (KP) sub-lord data is not available for this chart.
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {planetRows.length > 0 && (
        <div className="rounded-lg border border-border bg-card overflow-hidden">
          <div className="border-b border-border px-4 py-3">
            <h3 className="text-sm font-semibold text-foreground">
              KP Planetary Sub-Lords
            </h3>
            <p className="text-xs text-muted-foreground">
              Sign Lord, Nakshatra Star Lord, and Sub-Lord for each planet
            </p>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-border bg-muted/40 text-left text-[11px] uppercase tracking-wider text-muted-foreground">
                  <th className="px-3 py-2.5 font-medium">Planet</th>
                  <th className="px-3 py-2.5 font-medium">Sign</th>
                  <th className="px-3 py-2.5 font-medium">Sign Lord</th>
                  <th className="px-3 py-2.5 font-medium">Nakshatra</th>
                  <th className="px-3 py-2.5 font-medium">Star Lord</th>
                  <th className="px-3 py-2.5 font-medium">Sub Lord</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/60">
                {planetRows.map((row, idx) => (
                  <tr key={String(row.planet ?? idx)} className="hover:bg-muted/20 transition-colors">
                    <td className="px-3 py-2.5 font-medium text-foreground">{row.planet ?? "-"}</td>
                    <td className="px-3 py-2.5 text-muted-foreground">{row.sign ?? "-"}</td>
                    <td className="px-3 py-2.5 text-muted-foreground">{row.sign_lord ?? "-"}</td>
                    <td className="px-3 py-2.5 text-muted-foreground">{row.nakshatra ?? "-"}</td>
                    <td className="px-3 py-2.5 text-foreground">{row.nakshatra_lord ?? "-"}</td>
                    <td className="px-3 py-2.5 font-semibold text-primary">{row.sub_lord ?? "-"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {cuspRows.length > 0 && (
        <div className="rounded-lg border border-border bg-card overflow-hidden">
          <div className="border-b border-border px-4 py-3">
            <h3 className="text-sm font-semibold text-foreground">
              KP House Cusps
            </h3>
            <p className="text-xs text-muted-foreground">
              Placidus/KP cusp degrees with Sign, Star, and Sub-Lords
            </p>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-border bg-muted/40 text-left text-[11px] uppercase tracking-wider text-muted-foreground">
                  <th className="px-3 py-2.5 font-medium">House</th>
                  <th className="px-3 py-2.5 font-medium">Sign</th>
                  <th className="px-3 py-2.5 font-medium">Sign Lord</th>
                  <th className="px-3 py-2.5 font-medium">Star Lord</th>
                  <th className="px-3 py-2.5 font-medium">Sub Lord</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/60">
                {cuspRows.map((row, idx) => (
                  <tr key={String(row.house ?? idx)} className="hover:bg-muted/20 transition-colors">
                    <td className="px-3 py-2.5 tabular-nums font-medium text-foreground">
                      {row.house ?? idx + 1}
                    </td>
                    <td className="px-3 py-2.5 text-muted-foreground">{row.sign ?? "-"}</td>
                    <td className="px-3 py-2.5 text-muted-foreground">{row.sign_lord ?? "-"}</td>
                    <td className="px-3 py-2.5 text-foreground">{row.nakshatra_lord ?? "-"}</td>
                    <td className="px-3 py-2.5 font-semibold text-primary">{row.sub_lord ?? "-"}</td>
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
