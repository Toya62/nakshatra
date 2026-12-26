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
  let trimmed = text.trim();
  // Drop a leading code fence and any prose the model wrote before root.
  trimmed = trimmed.replace(/^```(?:openui|openui-lang)?\s*\n?/, "");
  const rootIdx = trimmed.search(/^root\s*=\s*VedicReading\s*\(/m);
  if (rootIdx > 0) {
    trimmed = trimmed.slice(rootIdx).trimStart();
  }
  // Drop a closing fence, complete or still streaming.
  trimmed = trimmed.replace(/\n?```\s*$/, "").trim();
  return trimmed;
}

function splitTopLevelArgs(body: string): string[] {
  const args: string[] = [];
  let current = "";
  let depth = 0;
  let inString = false;
  let escaped = false;
  for (const ch of body) {
    if (inString) {
      current += ch;
      if (escaped) escaped = false;
      else if (ch === "\\") escaped = true;
      else if (ch === '"') inString = false;
      continue;
    }
    if (ch === '"') {
      inString = true;
      current += ch;
      continue;
    }
    if (ch === "(" || ch === "[") {
      depth += 1;
      current += ch;
      continue;
    }
    if (ch === ")" || ch === "]") {
      depth -= 1;
      current += ch;
      continue;
    }
    if (ch === "," && depth === 0) {
      args.push(current.trim());
      current = "";
      continue;
    }
    current += ch;
  }
  if (current.trim()) args.push(current.trim());
  return args;
}

function decodeOpenUIArg(arg: string): string {
  const t = (arg || "").trim();
  if (!t || t === "null") return "";
  if (t.startsWith('"')) {
    try {
      return String(JSON.parse(t));
    } catch {
      return t.slice(1, -1).replace(/\\"/g, '"').replace(/\\n/g, " ");
    }
  }
  return t;
}

/** Plain, readable text for Copy. OpenUI programs are not readable raw. */
export function extractOpenUIText(program: string): string {
  const src = normalizeOpenUIResponse(program);
  if (!isOpenUIResponse(src)) return program;
  const lines = src.split("\n").map((line) => line.trim()).filter(Boolean);
  const flow: string[] = [];
  const cards: string[] = [];
  const followups: string[] = [];
  for (const line of lines) {
    const match = line.match(/^[A-Za-z_]\w*\s*=\s*([A-Za-z]\w*)\(([\s\S]*)\)\s*$/);
    if (!match) continue;
    const component = match[1];
    const args = splitTopLevelArgs(match[2]).map(decodeOpenUIArg);
    if (component === "VedicReading") {
      if (args[0]) flow.push(args[0]);
      if (args[1]) flow.push(args[1]);
    } else if (component === "SectionBlock") {
      if (args[0]) flow.push(args[0].replace(/^#{1,6}\s*/, ""));
      if (args[1]) flow.push(args[1]);
    } else if (component === "GrahaCard") {
      const [planet, sign, house, degree, dignity, nakshatra, retrograde, note] = args;
      const meta = [`${planet} in ${sign}, House ${house}`];
      if (degree) meta.push(degree);
      if (dignity) meta.push(dignity);
      if (nakshatra) meta.push(nakshatra);
      if (retrograde === "true") meta.push("Retrograde");
      cards.push(meta.join(" · ") + (note ? `\n${note}` : ""));
    } else if (component === "DashaTimeline") {
      const [mahadasha, antardasha, startDate, endDate, , interpretation] = args;
      const period = [mahadasha, antardasha].filter(Boolean).join(" / ");
      const dates = [startDate, endDate].filter(Boolean).join(" to ");
      cards.push(period + (dates ? ` (${dates})` : "") + (interpretation ? `\n${interpretation}` : ""));
    } else if (component === "YogaBadge") {
      const [name, category, , source, effect] = args;
      const title = [name, category].filter(Boolean).join(" - ");
      cards.push(title + (effect ? `\n${effect}` : "") + (source ? `\nSource: ${source}` : ""));
    } else if (component === "RemedyCard") {
      const [title, category, mantra, timing, instruction] = args;
      const head = [title, category].filter(Boolean).join(" - ");
      cards.push(
        head +
          (mantra ? `\nMantra: ${mantra}` : "") +
          (instruction ? `\n${instruction}` : "") +
          (timing ? `\n${timing}` : "")
      );
    } else if (component === "ScoreMeter") {
      const [label, score, maxScore, verdict] = args;
      cards.push(`${label}: ${score} / ${maxScore}${verdict ? ` (${verdict})` : ""}`);
    } else if (component === "FollowUpChip") {
      if (args[0]) followups.push(args[0]);
    }
  }
  const parts = [...flow];
  if (cards.length) parts.push(cards.join("\n\n"));
  if (followups.length) {
    parts.push("Suggested follow-up questions:\n- " + followups.join("\n- "));
  }
  return parts.join("\n\n").trim() || program;
}
