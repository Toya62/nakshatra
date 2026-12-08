import assert from "node:assert/strict";
import test from "node:test";
import { buildFormattedChartExport, windowDashaPeriods } from "./exportChartJson.ts";
import type { ChartData, VimshottariData } from "./types.ts";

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

test("buildFormattedChartExport windows the dasha trees to 2018-2035", () => {
  const dashas: VimshottariData = {
    birth_nakshatra: "Shravana",
    birth_nakshatra_lord: "Moon",
    balance_lord: "Moon",
    balance_years: 9.3,
    mahadashas: [
      // Entirely before the window: dropped.
      {
        lord: "Ketu",
        start: "1997-05-22 04:53:00",
        end: "2004-05-22 04:53:00",
        subs: [
          { lord: "Ketu", start: "1997-05-22 04:53:00", end: "1997-10-22 04:53:00" },
        ],
      },
      // Overlaps the window: kept, with only overlapping subs.
      {
        lord: "Mercury",
        start: "2016-09-22 04:53:00",
        end: "2033-09-22 04:53:00",
        subs: [
          { lord: "Saturn", start: "2016-09-22 04:53:00", end: "2017-09-22 04:53:00" },
          { lord: "Mercury", start: "2017-09-22 04:53:00", end: "2019-09-22 04:53:00" },
          { lord: "Ketu", start: "2019-09-22 04:53:00", end: "2020-09-22 04:53:00" },
        ],
      },
      // Entirely after the window: dropped.
      { lord: "Venus", start: "2040-09-22 04:53:00", end: "2060-09-22 04:53:00", subs: [] },
    ],
    current_md: {
      lord: "Mercury",
      start: "2016-09-22 04:53:00",
      end: "2033-09-22 04:53:00",
      subs: [
        { lord: "Mercury", start: "2017-09-22 04:53:00", end: "2019-09-22 04:53:00" },
      ],
    },
  };

  const chart: ChartData = {
    birth: {
      year: 1997,
      month: 5,
      day: 22,
      hour: 4,
      minute: 53,
      second: 0,
      latitude: 27.7,
      longitude: 83.48,
      timezone: "Asia/Kathmandu",
      place_name: "Palpa, Nepal",
      house_system: "WholeSign",
    },
    ayanamsa: { name: "jhora_lahiri", value: "23.72" },
    ascendant: {
      longitude: 15.0,
      sign: "Aries",
      degree_in_sign: 15.0,
      nakshatra: "Bharani",
      pada: 1,
      nakshatra_lord: "Venus",
    },
    rahu: {
      name: "Rahu",
      sign: "Leo",
      degree_in_sign: 10.0,
      nakshatra: "Magha",
      pada: 4,
      house: 5,
      longitude: 130.0,
      latitude: 0,
      speed: -0.05,
      nakshatra_lord: "Ketu",
      retrograde: true,
    },
    ketu: {
      name: "Ketu",
      sign: "Aquarius",
      degree_in_sign: 10.0,
      nakshatra: "Shatabhisha",
      pada: 2,
      house: 11,
      longitude: 310.0,
      latitude: 0,
      speed: -0.05,
      nakshatra_lord: "Rahu",
      retrograde: true,
    },
    planets: [],
    houses: [],
    vedic_aspects: [],
    dashas,
  };

  const out = buildFormattedChartExport(chart, {
    extendedDashas: {
      yogini: {
        system: "Yogini",
        mahadashas: [
          { lord: "Mangala", start: "1997-05-22 04:53:00", end: "2001-05-22 04:53:00" },
          { lord: "Pingala", start: "2030-05-22 04:53:00", end: "2036-05-22 04:53:00" },
        ],
      },
      tribhagi_balanced: {
        system: "Tribhagi",
        current_md: {
          lord: "Ketu",
          start: "2033-09-22 04:53:00",
          end: "2040-09-22 04:53:00",
          subs: [
            { lord: "Ketu", start: "2033-09-22 04:53:00", end: "2034-09-22 04:53:00" },
          ],
        },
        mahadashas: [
          { lord: "Sun", start: "1997-05-22 04:53:00", end: "2005-05-22 04:53:00" },
          { lord: "Ketu", start: "2033-09-22 04:53:00", end: "2040-09-22 04:53:00" },
          { lord: "Moon", start: "2048-07-10 04:53:00", end: "2055-07-10 04:53:00" },
        ],
      },
      tribhagi_unbalanced: {
        system: "Tribhagi",
        mahadashas: [
          { lord: "Sun", start: "2050-01-01 00:00:00", end: "2060-01-01 00:00:00" },
        ],
      },
    },
  });

  // Window marker is declared so the consumer knows the tree is partial.
  assert.deepEqual(out.dashas.dasha_window, { start: "2018-01-01", end: "2035-12-31" });

  // Vimshottari: only the Mercury MD survives, with only its overlapping subs.
  const vim = out.dashas.vimshottari as VimshottariData;
  assert.equal(vim.mahadashas.length, 1);
  assert.equal(vim.mahadashas[0].lord, "Mercury");
  assert.deepEqual(
    vim.mahadashas[0].subs?.map((s) => s.lord),
    ["Mercury", "Ketu"]
  );
  // Current-period pointers are preserved, not windowed away, but their
  // subs tree is not repeated in the export (it already lives in mahadashas).
  assert.equal(vim.current_md?.lord, "Mercury");
  assert.equal(vim.current_md?.subs, undefined);
  // The input chart is not mutated.
  assert.equal(dashas.mahadashas.length, 3);
  assert.equal(dashas.mahadashas[1].subs?.length, 3);
  assert.equal(dashas.current_md?.subs?.length, 1);

  // Extended: Yogini keeps only the overlapping MD. The real backend keys
  // are tribhagi_balanced / tribhagi_unbalanced, not "tribhagi": the
  // balanced tree keeps only the MD overlapping the window (the Moon MD
  // from 2048 is dropped), the unbalanced tree keeps none, and the
  // balanced current_md loses its repeated subs tree.
  const extended = out.dashas.extended as {
    yogini: { mahadashas: Array<{ lord: string }> };
    tribhagi_balanced: {
      mahadashas: Array<{ lord: string }>;
      current_md?: { lord: string; subs?: unknown };
    };
    tribhagi_unbalanced: { mahadashas: Array<{ lord: string }> };
  };
  assert.deepEqual(
    extended.yogini.mahadashas.map((m) => m.lord),
    ["Pingala"]
  );
  assert.deepEqual(
    extended.tribhagi_balanced.mahadashas.map((m) => m.lord),
    ["Ketu"]
  );
  assert.equal(extended.tribhagi_balanced.current_md?.lord, "Ketu");
  assert.equal(extended.tribhagi_balanced.current_md?.subs, undefined);
  assert.deepEqual(extended.tribhagi_unbalanced.mahadashas, []);

  // windowDashaPeriods tolerates missing input.
  assert.deepEqual(windowDashaPeriods(null), []);
  assert.deepEqual(windowDashaPeriods(undefined), []);
});
