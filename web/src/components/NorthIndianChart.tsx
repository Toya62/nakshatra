"use client";

import React, { useState, useMemo, forwardRef } from "react";
import { ChartData } from "@/lib/types";
import { getVargaAscendant, getVargaMoon } from "@/lib/varga";
import { useLanguage } from "@/context/LanguageContext";
import { getGrahaDignity, type DignityInfo } from "@/lib/chart/dignity";
import { getNorthIndianPillLayout } from "@/lib/chart/layout";

interface Props {
  chart: ChartData;
  varga?: string;
  size?: number;
}

interface GrahaStyle {
  abbr: string;
  glyph: string;
  name: string;
  color: string;
  bg: string;
  border: string;
}

const GRAHA_STYLES: Record<string, GrahaStyle> = {
  Asc: { abbr: "ASC", glyph: "⟐", name: "Ascendant", color: "var(--graha-asc, #fde047)", bg: "rgba(253, 224, 71, 0.18)", border: "rgba(253, 224, 71, 0.55)" },
  Su:  { abbr: "Su",  glyph: "☉",  name: "Sun",       color: "var(--graha-sun, #f59e0b)", bg: "rgba(245, 158, 11, 0.16)", border: "rgba(245, 158, 11, 0.45)" },
  Mo:  { abbr: "Mo",  glyph: "☽",  name: "Moon",      color: "var(--graha-moon, #e2e8f0)", bg: "rgba(148, 163, 184, 0.16)", border: "rgba(148, 163, 184, 0.45)" },
  Ma:  { abbr: "Ma",  glyph: "♂",  name: "Mars",      color: "var(--graha-mars, #f87171)", bg: "rgba(248, 113, 113, 0.16)", border: "rgba(248, 113, 113, 0.45)" },
  Me:  { abbr: "Me",  glyph: "☿",  name: "Mercury",   color: "var(--graha-mercury, #34d399)", bg: "rgba(52, 211, 153, 0.16)", border: "rgba(52, 211, 153, 0.45)" },
  Ju:  { abbr: "Ju",  glyph: "♃",  name: "Jupiter",   color: "var(--graha-jupiter, #fbbf24)", bg: "rgba(251, 191, 36, 0.16)", border: "rgba(251, 191, 36, 0.45)" },
  Ve:  { abbr: "Ve",  glyph: "♀",  name: "Venus",     color: "var(--graha-venus, #f472b6)", bg: "rgba(244, 114, 182, 0.16)", border: "rgba(244, 114, 182, 0.45)" },
  Sa:  { abbr: "Sa",  glyph: "♄",  name: "Saturn",    color: "var(--graha-saturn, #93c5fd)", bg: "rgba(147, 197, 253, 0.16)", border: "rgba(147, 197, 253, 0.45)" },
  Ra:  { abbr: "Ra",  glyph: "☊",  name: "Rahu",      color: "var(--graha-rahu, #c084fc)", bg: "rgba(192, 132, 252, 0.16)", border: "rgba(192, 132, 252, 0.45)" },
  Ke:  { abbr: "Ke",  glyph: "☋",  name: "Ketu",      color: "var(--graha-ketu, #cbd5e1)", bg: "rgba(203, 213, 225, 0.16)", border: "rgba(203, 213, 225, 0.45)" },
};

const SIGN_NAMES_TO_NUM: Record<string, number> = {
  Aries: 1, Taurus: 2, Gemini: 3, Cancer: 4, Leo: 5, Virgo: 6,
  Libra: 7, Scorpio: 8, Sagittarius: 9, Capricorn: 10, Aquarius: 11, Pisces: 12,
};

const ZODIAC_METADATA: Record<number, { english: string; sanskrit: string; lord: string; element: string }> = {
  1:  { english: "Aries",       sanskrit: "Mesha",       lord: "Mars",    element: "Fire"  },
  2:  { english: "Taurus",      sanskrit: "Vrishabha",   lord: "Venus",   element: "Earth" },
  3:  { english: "Gemini",      sanskrit: "Mithuna",     lord: "Mercury", element: "Air"   },
  4:  { english: "Cancer",      sanskrit: "Karka",       lord: "Moon",    element: "Water" },
  5:  { english: "Leo",         sanskrit: "Simha",       lord: "Sun",     element: "Fire"  },
  6:  { english: "Virgo",       sanskrit: "Kanya",       lord: "Mercury", element: "Earth" },
  7:  { english: "Libra",       sanskrit: "Tula",        lord: "Venus",   element: "Air"   },
  8:  { english: "Scorpio",     sanskrit: "Vrishchika",  lord: "Mars",    element: "Water" },
  9:  { english: "Sagittarius", sanskrit: "Dhanu",       lord: "Jupiter", element: "Fire"  },
  10: { english: "Capricorn",   sanskrit: "Makara",      lord: "Saturn",  element: "Earth" },
  11: { english: "Aquarius",    sanskrit: "Kumbha",      lord: "Saturn",  element: "Air"   },
  12: { english: "Pisces",      sanskrit: "Meena",       lord: "Jupiter", element: "Water" },
};

const BHAVA_METADATA: Record<number, { title: string; sanskrit: string; classification: string; significations: string }> = {
  1:  { title: "1st House", sanskrit: "Tanu Bhava",    classification: "Kendra & Trikona (Dharma)", significations: "Self, physical vitality, constitution & character" },
  2:  { title: "2nd House", sanskrit: "Dhana Bhava",   classification: "Maraka & Panaphara (Artha)", significations: "Wealth, family heritage, speech & resources" },
  3:  { title: "3rd House", sanskrit: "Sahaja Bhava",  classification: "Upachaya & Apoklima (Kama)", significations: "Courage, initiative, siblings & willpower" },
  4:  { title: "4th House", sanskrit: "Sukha Bhava",   classification: "Kendra (Moksha)", significations: "Mother, peace of mind, home, land & heart" },
  5:  { title: "5th House", sanskrit: "Putra Bhava",   classification: "Trikona (Dharma)", significations: "Intellect, past-life merit (Purva Punya) & creativity" },
  6:  { title: "6th House", sanskrit: "Ari/Roga Bhava", classification: "Dusthana & Upachaya (Artha)", significations: "Service, debt, competitors & health resilience" },
  7:  { title: "7th House", sanskrit: "Kalatra Bhava", classification: "Kendra & Maraka (Kama)", significations: "Spouse, partnership, contracts & public dealings" },
  8:  { title: "8th House", sanskrit: "Randhra Bhava", classification: "Dusthana (Moksha)", significations: "Longevity, transformation, mysteries & unearned wealth" },
  9:  { title: "9th House", sanskrit: "Dharma Bhava",  classification: "Trikona (Dharma)", significations: "Destiny, higher philosophy, guru, father & divine grace" },
  10: { title: "10th House", sanskrit: "Karma Bhava",  classification: "Kendra & Upachaya (Artha)", significations: "Career, public stature, authority & life work" },
  11: { title: "11th House", sanskrit: "Labha Bhava",  classification: "Upachaya (Kama)", significations: "Gains, fulfillment of hopes, elder peers & networks" },
  12: { title: "12th House", sanskrit: "Vyaya Bhava",  classification: "Dusthana (Moksha)", significations: "Moksha, foreign lands, sleep, solitude & spiritual liberation" },
};

interface PlanetBadgeData {
  key: string;
  label: string;
  name: string;
  isAsc?: boolean;
  isRetro?: boolean;
  degree?: string;
  nakshatra?: string;
  dignity: DignityInfo;
}

export const NorthIndianChart = forwardRef<SVGSVGElement, Props>(({ chart, varga = "D1", size = 520 }, ref) => {
  const { t, lang, num } = useLanguage();
  const [hoveredHouse, setHoveredHouse] = useState<number | null>(null);

  const w = 520;
  const h = 520;
  const cx = 260;
  const cy = 260;

  const vKey = varga.toUpperCase();
  const vData = chart.vargas && chart.vargas[vKey];
  const ascSignName = (vData && vKey !== "D1")
    ? (vData["Ascendant"] || chart.ascendant.sign)
    : chart.ascendant.sign;
  const ascSignNum = SIGN_NAMES_TO_NUM[ascSignName] || 1;

  // Map each house (1 to 12) to sign and formatted planet badges
  const houseData = useMemo(() => {
    const signPlanets: Record<string, PlanetBadgeData[]> = {
      Aries: [], Taurus: [], Gemini: [], Cancer: [], Leo: [], Virgo: [],
      Libra: [], Scorpio: [], Sagittarius: [], Capricorn: [], Aquarius: [], Pisces: [],
    };

    if (vData && vKey !== "D1") {
      const allPlanets = [...chart.planets, chart.rahu, chart.ketu];
      for (const p of allPlanets) {
        let vName = p.name;
        let abbr = p.name.slice(0, 2);
        if (p.name.includes("Rahu") || p.name.includes("North")) { vName = "North Node"; abbr = "Ra"; }
        else if (p.name.includes("Ketu") || p.name.includes("South")) { vName = "South Node"; abbr = "Ke"; }
        else if (p.name === "Mercury") abbr = "Me";
        else if (p.name === "Jupiter") abbr = "Ju";
        else if (p.name === "Venus") abbr = "Ve";
        else if (p.name === "Saturn") abbr = "Sa";
        else if (p.name === "Sun") abbr = "Su";
        else if (p.name === "Moon") abbr = "Mo";
        else if (p.name === "Mars") abbr = "Ma";

        const pSign = vData[vName] || p.sign;
        const signNumLocal = SIGN_NAMES_TO_NUM[pSign] || 1;
        const isNode = abbr === "Ra" || abbr === "Ke";
        if (signPlanets[pSign]) {
          signPlanets[pSign].push({
            key: abbr,
            label: abbr,
            name: p.name,
            isRetro: !isNode && p.retrograde,
            degree: `${p.degree_in_sign.toFixed(1)}°`,
            nakshatra: p.nakshatra,
            dignity: getGrahaDignity(p.name, signNumLocal),
          });
        }
      }
    } else {
      const allPlanets = [...chart.planets, chart.rahu, chart.ketu];
      for (const p of allPlanets) {
        let abbr = p.name.slice(0, 2);
        if (p.name.includes("Rahu") || p.name.includes("North")) abbr = "Ra";
        else if (p.name.includes("Ketu") || p.name.includes("South")) abbr = "Ke";
        else if (p.name === "Mercury") abbr = "Me";
        else if (p.name === "Jupiter") abbr = "Ju";
        else if (p.name === "Venus") abbr = "Ve";
        else if (p.name === "Saturn") abbr = "Sa";
        else if (p.name === "Sun") abbr = "Su";
        else if (p.name === "Moon") abbr = "Mo";
        else if (p.name === "Mars") abbr = "Ma";

        const signNumLocal = SIGN_NAMES_TO_NUM[p.sign] || 1;
        const isNode = abbr === "Ra" || abbr === "Ke";
        if (signPlanets[p.sign]) {
          signPlanets[p.sign].push({
            key: abbr,
            label: abbr,
            name: p.name,
            isRetro: !isNode && p.retrograde,
            degree: `${p.degree_in_sign.toFixed(1)}°`,
            nakshatra: p.nakshatra,
            dignity: getGrahaDignity(p.name, signNumLocal),
          });
        }
      }
    }

    const houses = [];
    for (let houseNum = 1; houseNum <= 12; houseNum++) {
      const signNum = ((ascSignNum - 1 + (houseNum - 1)) % 12) + 1;
      const meta = ZODIAC_METADATA[signNum];
      houses.push({
        houseNum,
        signNum,
        signName: meta.english,
        signSanskrit: meta.sanskrit,
        lord: meta.lord,
        element: meta.element,
        planets: signPlanets[meta.english] || [],
      });
    }
    return houses;
  }, [chart, varga, ascSignName, ascSignNum, vData, vKey]);

  // Chamber geometry: true triangle centroids (1/3 from flat edge) & symmetrical inner-corner sign anchors
  const chambers = [
    // House 1 (Top diamond — Kendra & Trikona)
    {
      house: 1,
      polygon: `${cx},0 130,130 ${cx},${cy} 390,130`,
      contentPos: { x: cx, y: 128 },
      signPos: { x: cx, y: 234 },
      type: "kendra-trikona" as const,
    },
    // House 2 (Top-left triangle)
    {
      house: 2,
      polygon: `0,0 ${cx},0 130,130`,
      contentPos: { x: 130, y: 45 },
      signPos: { x: 130, y: 108 },
      type: "regular" as const,
    },
    // House 3 (Left-upper triangle — Upachaya)
    {
      house: 3,
      polygon: `0,0 0,${cy} 130,130`,
      contentPos: { x: 52, y: 130 },
      signPos: { x: 108, y: 130 },
      type: "upachaya" as const,
    },
    // House 4 (Left diamond — Kendra)
    {
      house: 4,
      polygon: `0,${cy} 130,130 ${cx},${cy} 130,390`,
      contentPos: { x: 125, y: 260 },
      signPos: { x: 234, y: 264 },
      type: "kendra" as const,
    },
    // House 5 (Left-lower triangle — Trikona)
    {
      house: 5,
      polygon: `0,${cy} 0,${h} 130,390`,
      contentPos: { x: 52, y: 390 },
      signPos: { x: 108, y: 390 },
      type: "trikona" as const,
    },
    // House 6 (Bottom-left triangle — Dusthana)
    {
      house: 6,
      polygon: `0,${h} ${cx},${h} 130,390`,
      contentPos: { x: 130, y: 475 },
      signPos: { x: 130, y: 412 },
      type: "dusthana" as const,
    },
    // House 7 (Bottom diamond — Kendra)
    {
      house: 7,
      polygon: `${cx},${h} 130,390 ${cx},${cy} 390,390`,
      contentPos: { x: cx, y: 392 },
      signPos: { x: cx, y: 294 },
      type: "kendra" as const,
    },
    // House 8 (Bottom-right triangle — Dusthana)
    {
      house: 8,
      polygon: `${cx},${h} ${w},${h} 390,390`,
      contentPos: { x: 390, y: 475 },
      signPos: { x: 390, y: 412 },
      type: "dusthana" as const,
    },
    // House 9 (Right-lower triangle — Trikona)
    {
      house: 9,
      polygon: `${w},${cy} ${w},${h} 390,390`,
      contentPos: { x: 468, y: 390 },
      signPos: { x: 412, y: 390 },
      type: "trikona" as const,
    },
    // House 10 (Right diamond — Kendra)
    {
      house: 10,
      polygon: `${w},${cy} 390,130 ${cx},${cy} 390,390`,
      contentPos: { x: 395, y: 260 },
      signPos: { x: 286, y: 264 },
      type: "kendra" as const,
    },
    // House 11 (Right-upper triangle — Upachaya)
    {
      house: 11,
      polygon: `${w},${cy} ${w},0 390,130`,
      contentPos: { x: 468, y: 130 },
      signPos: { x: 412, y: 130 },
      type: "upachaya" as const,
    },
    // House 12 (Top-right triangle — Dusthana)
    {
      house: 12,
      polygon: `260,0 ${w},0 390,130`,
      contentPos: { x: 390, y: 45 },
      signPos: { x: 390, y: 108 },
      type: "dusthana" as const,
    },
  ];

  const activeHouseData = hoveredHouse ? houseData[hoveredHouse - 1] : null;
  const activeBhavaMeta = hoveredHouse ? BHAVA_METADATA[hoveredHouse] : null;

  // Footer strip values follow the selected divisional, like the wheel.
  const vargaAsc = useMemo(() => getVargaAscendant(chart, varga), [chart, varga]);
  const vargaMoon = useMemo(() => getVargaMoon(chart, varga), [chart, varga]);

  return (
    <div style={{ display: "flex", flexDirection: "column", alignItems: "center", width: "100%" }}>
      {/* SVG Container */}
      <svg
        ref={ref}
        width="100%"
        height="100%"
        viewBox={`0 0 ${w} ${h}`}
        role="img"
        aria-label={`North Indian ${varga} Kundali chart`}
        style={{
          width: "100%",
          maxWidth: `${size}px`,
          aspectRatio: "1 / 1",
          height: "auto",
          filter: "var(--chart-drop-shadow)",
          borderRadius: "var(--radius-lg)",
          background: "var(--chart-bg)",
          border: "1px solid var(--chart-border)",
          userSelect: "none",
          touchAction: "manipulation",
        }}
      >
        <defs>
          {/* Kendra Auspicious Radial Warmth */}
          <radialGradient id="kendraGlow" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="rgba(223, 177, 91, 0.15)" />
            <stop offset="70%" stopColor="rgba(223, 177, 91, 0.04)" />
            <stop offset="100%" stopColor="transparent" />
          </radialGradient>

          {/* Trikona Grace Indigo/Cyan Tint */}
          <radialGradient id="trikonaGlow" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="rgba(56, 189, 248, 0.12)" />
            <stop offset="70%" stopColor="rgba(56, 189, 248, 0.03)" />
            <stop offset="100%" stopColor="transparent" />
          </radialGradient>

          {/* Hover highlight illumination */}
          <radialGradient id="hoverGlow" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="rgba(252, 237, 190, 0.22)" />
            <stop offset="100%" stopColor="rgba(223, 177, 91, 0.08)" />
          </radialGradient>

          {/* Elevated pill card shadow for crisp separation */}
          <filter id="pillShadow" x="-10%" y="-15%" width="120%" height="135%">
            <feDropShadow dx="0" dy="1.5" stdDeviation="1.5" floodColor="rgba(0, 0, 0, 0.08)" />
          </filter>
        </defs>

        {/* Double Engraved Frame */}
        <rect x="1" y="1" width={w - 2} height={h - 2} rx="16" fill="none" stroke="var(--gold-border)" strokeWidth="2.5" />
        <rect x="7" y="7" width={w - 14} height={h - 14} rx="12" fill="none" stroke="var(--border-subtle)" strokeWidth="1" strokeDasharray="6 3" />

        {/* 4 Corner Rosette Accents */}
        {[[10, 10], [w - 10, 10], [10, h - 10], [w - 10, h - 10]].map(([rx, ry], idx) => (
          <g key={idx} transform={`translate(${rx}, ${ry})`}>
            <circle r="3.5" fill="var(--gold-vivid)" />
            <circle r="1.5" fill="var(--bg-void)" />
          </g>
        ))}

        {/* 1. Chamber Background Highlights & Hover Targets */}
        {chambers.map((ch) => {
          const isHovered = hoveredHouse === ch.house;
          let chamberFill = "transparent";
          if (isHovered) chamberFill = "url(#hoverGlow)";
          else if (ch.type === "kendra-trikona" || ch.type === "kendra") chamberFill = "url(#kendraGlow)";
          else if (ch.type === "trikona") chamberFill = "url(#trikonaGlow)";
          else if (ch.type === "dusthana") chamberFill = "var(--bg-subtle)";

          return (
            <polygon
              key={`bg-${ch.house}`}
              points={ch.polygon}
              fill={chamberFill}
              stroke={isHovered ? "var(--gold-vivid)" : "none"}
              strokeWidth={isHovered ? "2.5" : "0"}
              onMouseEnter={() => setHoveredHouse(ch.house)}
              onMouseLeave={() => setHoveredHouse(null)}
              onClick={() => setHoveredHouse((prev) => prev === ch.house ? null : ch.house)}
              style={{ cursor: "pointer", transition: "all 0.2s ease" }}
              pointerEvents="all"
            />
          );
        })}

        {/* 2. Structural Kundali Lines (Background Grid — Never Slices Across Planets) */}
        {/* Two Main Cross Diagonals */}
        <line x1="0" y1="0" x2={w} y2={h} stroke="var(--gold-border)" strokeWidth="1.6" pointerEvents="none" />
        <line x1="0" y1={h} x2={w} y2="0" stroke="var(--gold-border)" strokeWidth="1.6" pointerEvents="none" />

        {/* Center Rhombus (Diamond) Lines */}
        <polygon
          points={`${cx},0 ${w},${cy} ${cx},${h} 0,${cy}`}
          fill="none"
          stroke="var(--chart-grid-stroke)"
          strokeWidth="2"
          pointerEvents="none"
        />

        {/* 3. Foreground: Rashi Seals, LAGNA Apex & Borderless Planet Tokens */}
        {chambers.map((ch) => {
          const data = houseData[ch.house - 1];
          const planets = data ? data.planets : [];
          const isHovered = hoveredHouse === ch.house;

          return (
            <g
              key={`content-${ch.house}`}
              role="button"
              tabIndex={0}
              aria-label={`House ${ch.house}`}
              onMouseEnter={() => setHoveredHouse(ch.house)}
              onMouseLeave={() => setHoveredHouse(null)}
              onClick={() => setHoveredHouse((prev) => prev === ch.house ? null : ch.house)}
              onKeyDown={(e) => {
                if (e.key === "Enter" || e.key === " ") {
                  e.preventDefault();
                  setHoveredHouse((prev) => prev === ch.house ? null : ch.house);
                }
              }}
              onFocus={() => setHoveredHouse(ch.house)}
              onBlur={() => setHoveredHouse((prev) => prev === ch.house ? null : prev)}
              style={{ cursor: "pointer", pointerEvents: "all", outline: "none" }}
            >
              {/* Rashi Zodiac Number (Clean classical numeral, no white ball) */}
              <g transform={`translate(${ch.signPos.x}, ${ch.signPos.y})`}>
                {isHovered && (
                  <circle
                    r="13"
                    fill="var(--gold-dim)"
                    stroke="var(--gold-vivid)"
                    strokeWidth="1.2"
                  />
                )}
                <text
                  x="0"
                  y="5"
                  textAnchor="middle"
                  fill={isHovered ? "var(--gold-bright)" : "var(--chart-badge-text)"}
                  fontSize="17"
                  fontWeight="800"
                  fontFamily="var(--font-serif)"
                >
                  {num(data.signNum)}
                </text>
              </g>

              {/* House 1 Stacked Apex Label: LAGNA + degree below in wider part of diamond */}
              {ch.house === 1 && (
                <g pointerEvents="none">
                  <text
                    x={cx}
                    y="45"
                    textAnchor="middle"
                    fill="var(--gold-vivid)"
                    fontSize="13.5"
                    fontWeight="700"
                    fontFamily="var(--font-sans)"
                    letterSpacing="1.4"
                  >
                    {lang === "ne" ? "लग्न" : "LAGNA"}
                  </text>
                  {vKey === "D1" && (
                    <text
                      x={cx}
                      y="62"
                      textAnchor="middle"
                      fill="var(--text-mid)"
                      fontSize="12"
                      fontWeight="600"
                      fontFamily="var(--font-mono)"
                    >
                      {num(`${chart.ascendant.degree_in_sign.toFixed(1)}°`)}
                    </text>
                  )}
                </g>
              )}

              {/* Borderless Typographic Planet Tokens with Density Breakpoints */}
              <g transform={`translate(${ch.contentPos.x}, ${ch.contentPos.y})`}>
                {(() => {
                  const n = planets.length;
                  if (n === 0) return null;

                  const isDiamond = [1, 4, 7, 10].includes(ch.house);
                  const useTwoCol = n >= 3;
                  const showDegree = vKey === "D1" && n <= 2;
                  const fontSize = n >= 5 ? 13.5 : useTwoCol ? 14.5 : (vKey === "D1" ? 15.5 : 17);
                  const stepY = n >= 5 ? 18 : useTwoCol ? 21 : 26;
                  const colOffsetX = isDiamond ? 38 : 30;
                  const half = Math.ceil(n / 2);

                  return planets.map((p, pIdx) => {
                    const col = useTwoCol ? (pIdx < half ? 0 : 1) : 0;
                    const row = useTwoCol ? (pIdx < half ? pIdx : pIdx - half) : pIdx;
                    const rowCount = useTwoCol ? half : n;
                    const posX = useTwoCol ? (col === 0 ? -colOffsetX : colOffsetX) : 0;
                    const posY = (row - (rowCount - 1) / 2) * stepY + 4;
                    const style = GRAHA_STYLES[p.key] || {
                      abbr: p.label, glyph: "•", name: p.name, color: "var(--text-high)", bg: "var(--bg-subtle)", border: "var(--border-subtle)"
                    };

                    const labelText = lang === "ne"
                      ? (t.planets.glyphs[p.name as keyof typeof t.planets.glyphs] || p.label)
                      : p.label;

                    return (
                      <text
                        key={pIdx}
                        x={posX}
                        y={posY}
                        textAnchor="middle"
                        fontSize={fontSize}
                        fontWeight="700"
                        fontFamily="var(--font-sans)"
                      >
                        {!useTwoCol && (
                          <tspan fill={style.color}>{style.glyph} </tspan>
                        )}
                        <tspan fill={style.color}>{labelText}</tspan>
                        {p.isRetro && (
                          <tspan fill="var(--amber)" fontSize={fontSize - 1.5} fontWeight="800">
                            {" ℞"}
                          </tspan>
                        )}
                        {p.dignity?.symbol && (
                          <tspan
                            fill={p.dignity.isExalted ? "var(--emerald)" : p.dignity.isDebilitated ? "var(--rose)" : "var(--gold-vivid)"}
                            fontSize={fontSize - 1.5}
                            fontWeight="800"
                          >
                            {` ${p.dignity.symbol}`}
                          </tspan>
                        )}
                        {showDegree && p.degree && (
                          <tspan
                            fill="var(--text-mid)"
                            fontSize={fontSize - 2}
                            fontWeight="500"
                            fontFamily="var(--font-mono)"
                          >
                            {` ${num(p.degree)}`}
                          </tspan>
                        )}
                      </text>
                    );
                  });
                })()}
              </g>
            </g>
          );
        })}
      </svg>

      {/* Interactive Bhava Inspector Strip */}
      <div
        className="card"
        style={{
          marginTop: "var(--space-3)",
          padding: "var(--space-2-5) var(--space-4)",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: "var(--space-3)",
          fontSize: "var(--type-label)",
          background: "var(--bg-card)",
          border: "1px solid var(--border-card)",
          borderRadius: "var(--radius-md)",
          width: "100%",
          maxWidth: `${size}px`,
          minHeight: "46px",
          transition: "all 0.2s ease",
        }}
      >
        {activeHouseData && activeBhavaMeta ? (
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", width: "100%", gap: "var(--space-2)", flexWrap: "wrap" }}>
            <div style={{ display: "flex", alignItems: "center", gap: "var(--space-2)", flexWrap: "wrap" }}>
              <span style={{ color: "var(--gold-bright)", fontWeight: 700, fontFamily: "var(--font-serif)" }}>
                {activeBhavaMeta.title}
              </span>
              <span style={{ color: "var(--border-subtle)" }}>|</span>
              <span style={{ color: "var(--cyan-vivid)", fontWeight: 600 }}>
                {activeBhavaMeta.sanskrit}
              </span>
            </div>

            <div style={{ display: "flex", alignItems: "center", gap: "var(--space-2)", fontSize: "var(--type-micro)", flexWrap: "wrap" }}>
              <span style={{ color: "var(--text-high)", fontWeight: 600 }}>
                {lang === "ne" ? (t.zodiac.signs[activeHouseData.signName as keyof typeof t.zodiac.signs] || activeHouseData.signName) : `${activeHouseData.signName} (${activeHouseData.signSanskrit})`}
              </span>
              <span style={{ color: "var(--border-subtle)" }}>·</span>
              <span style={{ color: "var(--gold-vivid)", fontWeight: 600 }}>{lang === "ne" ? `स्वामी: ${t.planets.names[activeHouseData.lord as keyof typeof t.planets.names] || activeHouseData.lord}` : `Lord: ${activeHouseData.lord}`}</span>
              <span style={{ color: "var(--border-subtle)" }}>·</span>
              <span style={{ color: "var(--text-mid)", display: "inline-flex", flexWrap: "wrap", gap: "8px" }}>
                {activeHouseData.planets.length > 0
                  ? activeHouseData.planets.map((p, idx) => {
                      const style = GRAHA_STYLES[p.key];
                      const pName = lang === "ne" ? (t.planets.names[p.name as keyof typeof t.planets.names] || p.name) : p.name;
                      const degText = p.degree ? ` ${num(p.degree)}` : "";
                      const retroText = p.isRetro ? " ℞" : "";
                      const digSym = p.dignity?.symbol ? ` ${p.dignity.symbol}` : "";
                      const nakLabel = p.nakshatra
                        ? (lang === "ne" ? (t.nakshatras[p.nakshatra as keyof typeof t.nakshatras] || p.nakshatra) : p.nakshatra)
                        : "";
                      const nakAndDig = [nakLabel, p.dignity?.label || "Neutral"].filter(Boolean).join(" · ");
                      return (
                        <span key={idx} style={{ color: style?.color || "var(--text-high)", fontWeight: 600 }}>
                          {style?.glyph} {pName}
                          <span style={{ color: "var(--text-mid)", fontWeight: 500, fontFamily: "var(--font-mono)" }}>
                            {degText}{retroText}{digSym}
                          </span>
                          {nakAndDig && (
                            <span style={{ color: "var(--text-low)", fontWeight: 400 }}>
                              {` (${nakAndDig})`}
                            </span>
                          )}
                        </span>
                      );
                    })
                  : (lang === "ne" ? "ग्रह छैन" : "No grahas")}
              </span>
            </div>
          </div>
        ) : (
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", width: "100%", gap: "var(--space-2)", flexWrap: "wrap" }}>
            <div style={{ display: "flex", alignItems: "center", gap: "var(--space-2)", flexWrap: "wrap" }}>
              <span style={{ color: "var(--text-low)", fontSize: "0.82rem" }}>
                {lang === "ne" ? "लग्न" : "Lagna"}: <strong style={{ color: "var(--gold-bright)", fontFamily: "var(--font-mono)" }}>{lang === "ne" ? (t.zodiac.signs[vargaAsc.sign as keyof typeof t.zodiac.signs] || vargaAsc.sign) : vargaAsc.sign} {num(vargaAsc.degreeInSign.toFixed(1))}°</strong>
              </span>
              <span style={{ color: "var(--border-subtle)" }}>|</span>
              <span style={{ color: "var(--text-low)", fontSize: "0.82rem" }}>
                {lang === "ne" ? "चन्द्र" : "Moon"}: <strong style={{ color: "var(--text-high)", fontFamily: "var(--font-mono)" }}>{vargaMoon ? `${lang === "ne" ? (t.zodiac.signs[vargaMoon.sign as keyof typeof t.zodiac.signs] || vargaMoon.sign) : vargaMoon.sign} ${num(vargaMoon.degreeInSign.toFixed(1))}°` : "Moon"}</strong>
              </span>
            </div>
            <span style={{ color: "var(--text-mid)", fontSize: "0.76rem" }}>
              {lang === "ne" ? "भाव विवरण हेर्न कोठामा क्लिक गर्नुहोस्" : "Tap or hover house chamber to inspect"}
            </span>
          </div>
        )}
      </div>

      {/* Symbol Legend Micro-Footer */}
      <div
        style={{
          marginTop: "6px",
          fontSize: "12.5px",
          color: "var(--text-mid)",
          letterSpacing: "0.02em",
          textAlign: "center",
        }}
      >
        {lang === "ne" ? "★ स्वराशि · ↑ उच्च · ↓ नीच · ℞ वक्री" : "★ Own · ↑ Exalted · ↓ Debilitated · ℞ Retro"}
      </div>
    </div>
  );
});

NorthIndianChart.displayName = "NorthIndianChart";
