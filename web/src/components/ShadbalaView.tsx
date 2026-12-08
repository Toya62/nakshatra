"use client";

import React from "react";
import { ChartData, ShadbalaPlanetEntry } from "@/lib/types";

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
  const rows = normalizeShadbalaRows(chart.shadbala);

  if (rows.length === 0) {
    return (
      <div className="rounded-lg border border-border bg-card p-6 text-sm text-muted-foreground">
        Shadbala strength data is not available for this chart.
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="rounded-lg border border-border bg-card overflow-hidden">
        <div className="border-b border-border px-4 py-3 flex items-center justify-between">
          <div>
            <h3 className="text-sm font-semibold text-foreground">
              Shadbala (Six-Fold Planetary Strength)
            </h3>
            <p className="text-xs text-muted-foreground">
              Sthana, Dig, Kala, Cheshta, Naisargika, and Drik Bala in Shashtiamsas and Rupas
            </p>
          </div>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-border bg-muted/40 text-left text-[11px] uppercase tracking-wider text-muted-foreground">
                <th className="px-3 py-2.5 font-medium">Planet</th>
                <th className="px-3 py-2.5 font-medium text-right">Sthana</th>
                <th className="px-3 py-2.5 font-medium text-right">Dig</th>
                <th className="px-3 py-2.5 font-medium text-right">Kala</th>
                <th className="px-3 py-2.5 font-medium text-right">Cheshta</th>
                <th className="px-3 py-2.5 font-medium text-right">Naisargika</th>
                <th className="px-3 py-2.5 font-medium text-right">Drik</th>
                <th className="px-3 py-2.5 font-medium text-right">Total (Rupas)</th>
                <th className="px-3 py-2.5 font-medium text-right">Required</th>
                <th className="px-3 py-2.5 font-medium text-right">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border/60">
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
                  <tr key={name} className="hover:bg-muted/20 transition-colors">
                    <td className="px-3 py-2.5 font-medium text-foreground">{name}</td>
                    <td className="px-3 py-2.5 text-right tabular-nums text-muted-foreground">
                      {fmtNum(entry.sthana_bala)}
                    </td>
                    <td className="px-3 py-2.5 text-right tabular-nums text-muted-foreground">
                      {fmtNum(entry.dig_bala)}
                    </td>
                    <td className="px-3 py-2.5 text-right tabular-nums text-muted-foreground">
                      {fmtNum(entry.kala_bala)}
                    </td>
                    <td className="px-3 py-2.5 text-right tabular-nums text-muted-foreground">
                      {fmtNum(entry.cheshta_bala)}
                    </td>
                    <td className="px-3 py-2.5 text-right tabular-nums text-muted-foreground">
                      {fmtNum(entry.naisargika_bala)}
                    </td>
                    <td className="px-3 py-2.5 text-right tabular-nums text-muted-foreground">
                      {fmtNum(entry.drik_bala)}
                    </td>
                    <td className="px-3 py-2.5 text-right tabular-nums font-semibold text-foreground">
                      {fmtNum(rupas ?? entry.total_shashtiamsas)}
                    </td>
                    <td className="px-3 py-2.5 text-right tabular-nums text-muted-foreground">
                      {fmtNum(req)}
                    </td>
                    <td className="px-3 py-2.5 text-right">
                      {isStrong === null ? (
                        <span className="text-muted-foreground">-</span>
                      ) : isStrong ? (
                        <span className="inline-flex items-center rounded px-1.5 py-0.5 text-[10px] font-medium bg-emerald-500/10 text-emerald-700 dark:text-emerald-400">
                          Strong
                        </span>
                      ) : (
                        <span className="inline-flex items-center rounded px-1.5 py-0.5 text-[10px] font-medium bg-amber-500/10 text-amber-700 dark:text-amber-400">
                          Weak
                        </span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
