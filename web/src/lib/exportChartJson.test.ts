import assert from "node:assert/strict";
import test from "node:test";
import { buildFormattedChartExport } from "./exportChartJson.ts";
import type { ChartData } from "./types.ts";

test("buildFormattedChartExport organizes core and extended Jyotish sections cleanly", () => {
  const sampleChart: ChartData = {
    birth: {
      year: 1990,
      month: 5,
      day: 15,
      hour: 14,
      minute: 30,
      second: 0,
      latitude: 27.7172,
      longitude: 85.324,
      timezone: "Asia/Kathmandu",
      place_name: "Kathmandu, Nepal",
      house_system: "WholeSign",
    },
    ayanamsa: { name: "jhora_lahiri", value: "23.72" },
    ascendant: {
      longitude: 155.75,
      sign: "Virgo",
      degree_in_sign: 5.75,
      nakshatra: "Uttara Phalguni",
      pada: 3,
      nakshatra_lord: "Sun",
    },
    rahu: {
      name: "Rahu",
      sign: "Capricorn",
      degree_in_sign: 16.0,
      nakshatra: "Shravana",
      pada: 2,
      house: 5,
      longitude: 286.0,
      latitude: 0,
      speed: -0.05,
      nakshatra_lord: "Moon",
      retrograde: true,
    },
    ketu: {
      name: "Ketu",
      sign: "Cancer",
      degree_in_sign: 16.0,
      nakshatra: "Pushya",
      pada: 4,
      house: 11,
      longitude: 106.0,
      latitude: 0,
      speed: -0.05,
      nakshatra_lord: "Saturn",
      retrograde: true,
    },
    planets: [
      {
        name: "Moon",
        sign: "Capricorn",
        degree_in_sign: 10.9,
        nakshatra: "Shravana",
        pada: 1,
        house: 5,
        longitude: 280.9,
        latitude: 0,
        speed: 13.1,
        nakshatra_lord: "Moon",
        retrograde: false,
      },
    ],
    houses: [],
    vedic_aspects: [],
    dashas: {
      birth_nakshatra: "Shravana",
      birth_nakshatra_lord: "Moon",
      balance_lord: "Moon",
      balance_years: 9.3,
      mahadashas: [],
    },
    vargas: { D1: {}, D9: {} },
    ashtakavarga: {
      sarvashtakavarga: [28, 30, 25, 31, 29, 27, 26, 32, 28, 30, 26, 25],
      bhinnashtakavarga: {},
      kakshya: {
        Sun: [{ sign: "Aries", kakshyas: [{ lord: "Mars", bindus: 1 }] }],
      },
    },
    panchanga: { tithi: { name: "Dashami" } },
    shadbala: { Sun: { total_rupas: 6.2 } },
    upagrahas: { Gulika: { sign: "Leo" } },
    yogas: { active_yogas: ["Budhaditya"] },
    transits: { sade_sati: { is_active: false, phase: "None" } },
    kp: { sub_lord: "Venus" },
    bhava_chalit: { houses: [] },
    lal_kitab: { remedies: [] },
  };

  const out = buildFormattedChartExport(sampleChart, {
    extendedDashas: { yogini: [] },
    doshas: { mangalik: false },
    specialLagnas: { hora_lagna: "Leo" },
    varshaphal: { year: 2026 },
  });

  assert.equal(out.schema, "nakshatra.chart.v2");
  assert.equal(out.lineage.ayanamsa, "jhora_lahiri");
  assert.equal(out.lagna_and_moon.moon?.sign, "Capricorn");
  assert.deepEqual(out.sav, [28, 30, 25, 31, 29, 27, 26, 32, 28, 30, 26, 25]);
  assert.deepEqual(out.panchanga, { tithi: { name: "Dashami" } });
  assert.deepEqual(out.shadbala, { Sun: { total_rupas: 6.2 } });
  assert.deepEqual(out.upagrahas, { Gulika: { sign: "Leo" } });
  assert.deepEqual(out.yogas, { active_yogas: ["Budhaditya"] });
  assert.deepEqual(out.doshas, { mangalik: false });
  assert.deepEqual(out.dashas.extended, { yogini: [] });
  assert.deepEqual(out.transits, { sade_sati: { is_active: false, phase: "None" } });
  assert.deepEqual(out.kp, { sub_lord: "Venus" });
  assert.deepEqual(out.bhava_chalit, { houses: [] });
  assert.deepEqual(out.lal_kitab, { remedies: [] });
  assert.deepEqual(out.ashtakavarga?.kakshya, {
    Sun: [{ sign: "Aries", kakshyas: [{ lord: "Mars", bindus: 1 }] }],
  });
});
