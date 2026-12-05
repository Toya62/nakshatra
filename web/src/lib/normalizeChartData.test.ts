import assert from "node:assert/strict";
import test from "node:test";
import { normalizeChartData } from "./chartData.ts";
import type { RawChartData } from "./chartData.ts";
import { buildFormattedChartExport } from "./exportChartJson.ts";

// Raw `/chart` payload exactly as the backend returns it (see
// nakshatra/core.py): birth input under `birth_data`, ayanamsa as a plain
// string plus a numeric `ayanamsa_value` — not the `birth` /
// `ayanamsa: { name, value }` shape the frontend `ChartData` type declares.
// Synthetic fixture only: not a real person's chart. Values are arbitrary
// and chosen so the assertions below stay readable.
const rawChart = {
  birth_data: {
    year: 2000,
    month: 1,
    day: 1,
    hour: 12,
    minute: 0,
    second: 0,
    latitude: 0,
    longitude: 0,
    timezone: "UTC",
    place_name: "Test City",
    house_system: "WholeSign",
  },
  ayanamsa: "jhora_lahiri",
  ayanamsa_value: 23.72,
  ascendant: {
    longitude: 155.75,
    sign: "Virgo",
    degree_in_sign: 5.75,
    nakshatra: "Uttara Phalguni",
    pada: 3,
    nakshatra_lord: "Sun",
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
  houses: [],
} as unknown as RawChartData;

test("normalizeChartData maps the raw API shape to ChartData", () => {
  const chart = normalizeChartData(rawChart);
  assert.equal(chart.birth.year, 2000);
  assert.equal(chart.birth.place_name, "Test City");
  assert.equal(chart.birth.house_system, "WholeSign");
  assert.deepEqual(chart.ayanamsa, { name: "jhora_lahiri", value: "23.72" });
});

test("normalizeChartData leaves an already-typed chart unchanged", () => {
  const chart = normalizeChartData({
    ...rawChart,
    birth: rawChart.birth_data,
    ayanamsa: { name: "jhora_lahiri", value: "23.72" },
  });
  assert.equal(chart.birth.year, 2000);
  assert.deepEqual(chart.ayanamsa, { name: "jhora_lahiri", value: "23.72" });
});

test("JSON export works on a chart normalized from the raw API shape", () => {
  // Regression test for the Kundali JSON download: before the fix,
  // `chart.birth` was undefined at runtime, so buildFormattedChartExport
  // threw `TypeError: Cannot read properties of undefined (reading
  // 'house_system')` and the download silently never happened.
  const chart = normalizeChartData(rawChart);
  const out = buildFormattedChartExport(chart, {
    extendedDashas: null,
    doshas: null,
    specialLagnas: null,
    varshaphal: null,
  });
  assert.equal(out.native.year, 2000);
  assert.equal(out.lineage.ayanamsa, "jhora_lahiri");
  assert.equal(out.lineage.ayanamsa_value, "23.72");
  assert.equal(out.lineage.house_system, "WholeSign");
  // This is what the download button stringifies into the .json blob.
  assert.doesNotThrow(() => JSON.stringify(out, null, 2));
});
