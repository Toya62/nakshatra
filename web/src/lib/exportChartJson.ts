import type { ChartData } from "./types.ts";

export interface ExtendedExportSections {
  extendedDashas?: unknown | null;
  doshas?: unknown | null;
  specialLagnas?: unknown | null;
  varshaphal?: unknown | null;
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
      vimshottari: chart.dashas ?? null,
      extended: extended.extendedDashas ?? null,
    },
    ashtakavarga: chart.ashtakavarga ?? null,
    sav: chart.ashtakavarga?.sarvashtakavarga ?? null,
    doshas: extended.doshas ?? null,
    special_lagnas: extended.specialLagnas ?? null,
    varshaphal: extended.varshaphal ?? null,
    vedic_aspects: chart.vedic_aspects ?? [],
    transits: chart.transits ?? null,
    kp: chart.kp ?? null,
    bhava_chalit: chart.bhava_chalit ?? null,
    lal_kitab: chart.lal_kitab ?? null,
  };
}
