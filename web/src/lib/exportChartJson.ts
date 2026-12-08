import type { ChartData, DashaPeriod, VimshottariData } from "./types.ts";

export interface ExtendedExportSections {
  extendedDashas?: unknown | null;
  doshas?: unknown | null;
  specialLagnas?: unknown | null;
  varshaphal?: unknown | null;
}

// The exported dasha trees are windowed to this range so the file stays
// small enough to arrive complete. The full 120-year Vimshottari cycle
// plus the multi-cycle Yogini/Tribhagi trees are most of the file, and
// the sections after them (tribhagi, ashtakavarga, transits, kp) were
// getting cut off. Only the export is windowed; the in-app chart keeps
// the full tree.
export const DASHA_EXPORT_WINDOW = {
  start: "2018-01-01 00:00:00",
  end: "2035-12-31 23:59:59",
} as const;

function periodOverlapsWindow(period: DashaPeriod, start: string, end: string): boolean {
  if (!period.start || !period.end) return true;
  return period.start <= end && period.end >= start;
}

export function windowDashaPeriods(
  periods: DashaPeriod[] | undefined | null,
  start: string = DASHA_EXPORT_WINDOW.start,
  end: string = DASHA_EXPORT_WINDOW.end
): DashaPeriod[] {
  if (!periods) return [];
  const out: DashaPeriod[] = [];
  for (const period of periods) {
    if (!periodOverlapsWindow(period, start, end)) continue;
    out.push({
      ...period,
      subs: period.subs ? windowDashaPeriods(period.subs, start, end) : period.subs,
    });
  }
  return out;
}

function windowVimshottari(dashas: VimshottariData): VimshottariData {
  return {
    ...dashas,
    mahadashas: windowDashaPeriods(dashas.mahadashas),
  };
}

function windowExtendedDashas(extended: unknown | null | undefined): unknown | null {
  if (!extended || typeof extended !== "object") return extended ?? null;
  const out: Record<string, unknown> = { ...(extended as Record<string, unknown>) };
  for (const key of ["yogini", "tribhagi"]) {
    const system = (extended as Record<string, unknown>)[key];
    if (
      system &&
      typeof system === "object" &&
      Array.isArray((system as Record<string, unknown>).mahadashas)
    ) {
      out[key] = {
        ...(system as Record<string, unknown>),
        mahadashas: windowDashaPeriods(
          (system as Record<string, unknown>).mahadashas as DashaPeriod[]
        ),
      };
    }
  }
  return out;
}

export function buildFormattedChartExport(
  chart: ChartData,
  extended: ExtendedExportSections = {}
) {
  const moon = chart.planets.find((p) => p.name === "Moon") ?? null;

  return {
    schema: "nakshatra.chart.v2",
    exported_at: new Date().toISOString(),
    native: chart.birth,
    lineage: {
      zodiac: "Sidereal",
      ayanamsa: chart.ayanamsa.name,
      ayanamsa_value: chart.ayanamsa.value,
      house_system: chart.birth.house_system ?? "WholeSign",
    },
    lagna_and_moon: {
      ascendant: chart.ascendant,
      moon,
      rahu: chart.rahu,
      ketu: chart.ketu,
    },
    planets: chart.planets,
    houses: chart.houses,
    vargas: chart.vargas ?? null,
    d10_chart: chart.d10_chart ?? null,
    panchanga: chart.panchanga ?? null,
    shadbala: chart.shadbala ?? null,
    upagrahas: chart.upagrahas ?? null,
    yogas: chart.yogas ?? null,
    dashas: {
      vimshottari: chart.dashas ? windowVimshottari(chart.dashas) : null,
      dasha_window: {
        start: DASHA_EXPORT_WINDOW.start.slice(0, 10),
        end: DASHA_EXPORT_WINDOW.end.slice(0, 10),
      },
      extended: windowExtendedDashas(extended.extendedDashas),
    },
    ashtakavarga: chart.ashtakavarga ?? null,
    sav: chart.ashtakavarga?.sarvashtakavarga ?? null,
    doshas: extended.doshas ?? null,
    specialLagnas: extended.specialLagnas ?? null,
    varshaphal: extended.varshaphal ?? null,
    vedic_aspects: chart.vedic_aspects ?? [],
    transits: chart.transits ?? null,
    kp: chart.kp ?? null,
    bhava_chalit: chart.bhava_chalit ?? null,
    lal_kitab: chart.lal_kitab ?? null,
  };
}
