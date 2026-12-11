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

// A current-period pointer repeats the whole subs tree that already lives
// under mahadashas. Drop it from the export copy only; the input is untouched.
function stripSubs(period: DashaPeriod | undefined): DashaPeriod | undefined {
  if (!period) return undefined;
  const copy: DashaPeriod = { ...period };
  delete copy.subs;
  return copy;
}

const CURRENT_POINTERS = ["current_md", "current_ad", "current_pd", "current_sd"] as const;

function windowVimshottari(dashas: VimshottariData): VimshottariData {
  const out: VimshottariData = {
    ...dashas,
    mahadashas: windowDashaPeriods(dashas.mahadashas),
  };
  for (const ptr of CURRENT_POINTERS) {
    const p = dashas[ptr];
    if (p) out[ptr] = stripSubs(p);
  }
  return out;
}

// Window every dasha system in the extended report, whichever key it sits
// under (yogini, tribhagi_balanced, tribhagi_unbalanced, ...). The key
// names come from the backend endpoint, so they are matched by shape
// (an object with a mahadashas array), never by a hardcoded list.
function windowExtendedDashas(extended: unknown | null | undefined): unknown | null {
  if (!extended || typeof extended !== "object") return extended ?? null;
  const out: Record<string, unknown> = { ...(extended as Record<string, unknown>) };
  for (const [key, system] of Object.entries(extended as Record<string, unknown>)) {
    if (!system || typeof system !== "object") continue;
    const sys = system as Record<string, unknown>;
    const next: Record<string, unknown> = { ...sys };
    let changed = false;
    if (Array.isArray(sys.mahadashas)) {
      next.mahadashas = windowDashaPeriods(sys.mahadashas as DashaPeriod[]);
      changed = true;
    }
    for (const ptr of CURRENT_POINTERS) {
      const p = sys[ptr];
      if (p && typeof p === "object") {
        const copy = { ...(p as Record<string, unknown>) };
        delete copy.subs;
        next[ptr] = copy;
        changed = true;
      }
    }
    if (changed) out[key] = next;
  }
  return out;
}

function stripKakshya(ashtakavarga: ChartData["ashtakavarga"]): ChartData["ashtakavarga"] | null {
  if (!ashtakavarga) return null;
  const copy = { ...ashtakavarga } as Record<string, unknown>;
  delete copy.kakshya;
  return copy as unknown as ChartData["ashtakavarga"];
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
    ashtakavarga: stripKakshya(chart.ashtakavarga),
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
