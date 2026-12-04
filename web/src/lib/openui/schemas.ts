import { z } from "zod/v4";

export const GrahaCardProps = z.object({
  planet: z.string().describe("Planet name, e.g. Sun, Moon, Saturn, Jupiter"),
  sign: z.string().describe("Zodiac sign name, e.g. Leo, Aries, Aquarius"),
  house: z.number().describe("House number 1 to 12"),
  degree: z.string().optional().describe("Formatted degree in sign, e.g. 14.32 deg"),
  dignity: z
    .enum(["exalted", "own", "moolatrikona", "friend", "neutral", "enemy", "debilitated"])
    .optional()
    .describe("Planetary dignity state"),
  nakshatra: z.string().optional().describe("Nakshatra and pada, e.g. Magha Pada 2"),
  retrograde: z.boolean().optional().describe("Whether planet is retrograde (Vakri)"),
  note: z.string().describe("Concise classical interpretation of this placement"),
});

export const DashaTimelineProps = z.object({
  mahadasha: z.string().describe("Active Mahadasha planet"),
  antardasha: z.string().optional().describe("Active Antardasha planet"),
  startDate: z.string().describe("Period start date"),
  endDate: z.string().describe("Period end date"),
  progressPercent: z.number().optional().describe("Completion percentage 0-100"),
  interpretation: z.string().describe("Key results of this Dasha period"),
});

export const YogaBadgeProps = z.object({
  name: z.string().describe("Yoga name, e.g. Budhaditya Yoga, Gajakesari Yoga"),
  category: z.string().describe("Category, e.g. Raja Yoga, Dhana Yoga, Dosha"),
  status: z.enum(["auspicious", "challenging", "mixed"]).optional().describe("Overall effect polarity"),
  source: z.string().optional().describe("Classical treatise reference"),
  effect: z.string().describe("Predicted manifestation"),
});

export const RemedyCardProps = z.object({
  title: z.string().describe("Remedy title"),
  category: z.string().describe("Mantra, Dana (Charity), Vrata, or Deity Worship"),
  mantra: z.string().optional().describe("Sanskrit mantra text if applicable"),
  timing: z.string().optional().describe("Recommended day, hora, or count"),
  instruction: z.string().describe("Actionable, non-fatalistic guidance"),
});

export const ScriptureQuoteProps = z.object({
  work: z.string().describe("Classical work name"),
  chapter: z.string().optional().describe("Chapter or Adhyaya"),
  verse: z.string().optional().describe("Shloka / verse number"),
  excerpt: z.string().describe("Relevant scriptural principle or quote"),
  citationIndex: z.number().optional().describe("1-based reference index from retrieved context"),
});

export const ScoreMeterProps = z.object({
  label: z.string().describe("Factor label, e.g. Career Strength, Ashtakoota Score"),
  score: z.number().describe("Numeric score"),
  maxScore: z.number().describe("Maximum possible score"),
  verdict: z.string().optional().describe("Short qualitative rating"),
});

export const FollowUpChipProps = z.object({
  question: z.string().describe("Suggested next question"),
});

export function isOpenUIResponse(text: string): boolean {
  if (!text) return false;
  const trimmed = text.trim();
  return /^root\s*=\s*VedicReading\s*\(/m.test(trimmed) || /^```(?:openui|openui-lang)?\s*\n?root\s*=\s*VedicReading\s*\(/m.test(trimmed);
}

export function normalizeOpenUIResponse(text: string): string {
  const trimmed = text.trim();
  const fenceMatch = trimmed.match(/^```(?:openui|openui-lang)?\s*\n([\s\S]*?)(?:\n```)?$/);
  if (fenceMatch) {
    return fenceMatch[1].trim();
  }
  return trimmed;
}
