import type { BirthDataInput } from "./types.ts";

export const ZODIAC_ORDER = [
  "Aries",
  "Taurus",
  "Gemini",
  "Cancer",
  "Leo",
  "Virgo",
  "Libra",
  "Scorpio",
  "Sagittarius",
  "Capricorn",
  "Aquarius",
  "Pisces",
] as const;

export interface SignTraitProfile {
  lord: string;
  temperament: string;
  careerFocus: string;
}

export const SIGN_PROFILES: Record<string, SignTraitProfile> = {
  Aries: { lord: "Mars", temperament: "Fast-moving, pioneering, direct under pressure", careerFocus: "Independent leadership, engineering, competitive roles" },
  Taurus: { lord: "Venus", temperament: "Steady, sensory, security-oriented, deliberate", careerFocus: "Finance, design, tangible assets, hospitality" },
  Gemini: { lord: "Mercury", temperament: "Curious, verbal, adaptable, analytical", careerFocus: "Media, trade, software, teaching, writing" },
  Cancer: { lord: "Moon", temperament: "Protective, intuitive, home and family anchored", careerFocus: "Care, real estate, public service, nourishment" },
  Leo: { lord: "Sun", temperament: "Dignified, expressive, pride in craft and authority", careerFocus: "Executive governance, stage, creative direction" },
  Virgo: { lord: "Mercury", temperament: "Detail-driven, service-oriented, methodical problem solver", careerFocus: "Analysis, healthcare, law, systems, editing" },
  Libra: { lord: "Venus", temperament: "Diplomatic, partnership-focused, harmony-seeking", careerFocus: "Law, negotiation, design, client advisory" },
  Scorpio: { lord: "Mars", temperament: "Intense, private, investigative, resilient", careerFocus: "Research, surgery, crisis management, deep finance" },
  Sagittarius: { lord: "Jupiter", temperament: "Principled, philosophical, optimistic, restless to learn", careerFocus: "Higher education, advisory, publishing, travel" },
  Capricorn: { lord: "Saturn", temperament: "Disciplined, pragmatic, long-horizon builder", careerFocus: "Institutions, operations, administration, real assets" },
  Aquarius: { lord: "Saturn", temperament: "Systems-minded, detached, community or reform oriented", careerFocus: "Technology, networks, research, social architecture" },
  Pisces: { lord: "Jupiter", temperament: "Empathetic, imaginative, contemplative, porous boundaries", careerFocus: "Healing, arts, spiritual guidance, behind-the-scenes strategy" },
};

export interface LagnaBoundaryInfo {
  currentSign: string;
  adjacentSign: string;
  degreeInSign: number;
  distanceDeg: number;
  direction: "early" | "late";
  shiftMinutes: number;
}

export function detectLagnaBoundary(
  sign: string,
  degreeInSign: number,
  thresholdDeg: number = 2.0,
): LagnaBoundaryInfo | null {
  const idx = ZODIAC_ORDER.indexOf(sign as (typeof ZODIAC_ORDER)[number]);
  if (idx === -1 || !Number.isFinite(degreeInSign)) {
    return null;
  }
  if (degreeInSign < thresholdDeg) {
    const prevIdx = (idx + 11) % 12;
    return {
      currentSign: sign,
      adjacentSign: ZODIAC_ORDER[prevIdx],
      degreeInSign,
      distanceDeg: Number(degreeInSign.toFixed(2)),
      direction: "early",
      shiftMinutes: -8,
    };
  }
  if (degreeInSign > 30 - thresholdDeg) {
    const nextIdx = (idx + 1) % 12;
    return {
      currentSign: sign,
      adjacentSign: ZODIAC_ORDER[nextIdx],
      degreeInSign,
      distanceDeg: Number((30 - degreeInSign).toFixed(2)),
      direction: "late",
      shiftMinutes: 8,
    };
  }
  return null;
}

export function shiftBirthMinutes(
  birth: BirthDataInput,
  deltaMinutes: number,
): BirthDataInput {
  const dt = new Date(
    Date.UTC(birth.year, birth.month - 1, birth.day, birth.hour, birth.minute + deltaMinutes),
  );
  return {
    ...birth,
    year: dt.getUTCFullYear(),
    month: dt.getUTCMonth() + 1,
    day: dt.getUTCDate(),
    hour: dt.getUTCHours(),
    minute: dt.getUTCMinutes(),
  };
}
