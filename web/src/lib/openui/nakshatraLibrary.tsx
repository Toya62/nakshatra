"use client";

import React from "react";
import { defineComponent, createLibrary, type ComponentRenderProps } from "@openuidev/react-lang";
import { z } from "zod/v4";
import {
  Clock,
  BookOpen,
  ShieldCheck,
  Award,
  Compass,
  ArrowUpRight,
  Flame,
} from "lucide-react";
import { useLanguage } from "@/context/LanguageContext";
import {
  GrahaCardProps,
  DashaTimelineProps,
  YogaBadgeProps,
  RemedyCardProps,
  ScriptureQuoteProps,
  ScoreMeterProps,
  FollowUpChipProps,
  isOpenUIResponse,
  normalizeOpenUIResponse,
} from "./schemas";

export { isOpenUIResponse, normalizeOpenUIResponse };

const DIGNITY_COLORS: Record<string, { bg: string; border: string; text: string }> = {
  exalted: { bg: "var(--emerald-dim)", border: "rgba(16,185,129,0.32)", text: "var(--emerald)" },
  own: { bg: "var(--gold-dim)", border: "var(--gold-border)", text: "var(--gold-bright)" },
  moolatrikona: { bg: "var(--gold-dim)", border: "var(--gold-border)", text: "var(--gold-vivid)" },
  friend: { bg: "var(--cyan-dim)", border: "var(--cyan-border)", text: "var(--cyan-vivid)" },
  neutral: { bg: "var(--bg-subtle)", border: "var(--border-card)", text: "var(--text-mid)" },
  enemy: { bg: "var(--amber-dim)", border: "rgba(245,158,11,0.30)", text: "var(--amber)" },
  debilitated: { bg: "var(--rose-dim)", border: "rgba(244,63,94,0.32)", text: "var(--rose)" },
};

const GrahaCardView: React.FC<ComponentRenderProps<z.infer<typeof GrahaCardProps>>> = ({ props, bindSource }) => {
  const { lang, num } = useLanguage();
  const dignityKey = (props.dignity || "neutral").toLowerCase();
  const palette = DIGNITY_COLORS[dignityKey] || DIGNITY_COLORS.neutral;
  const isNe = lang === "ne";

  return (
    <div
      {...bindSource?.()}
      className="card"
      style={{
        padding: "var(--space-4)",
        background: "var(--bg-card)",
        border: "1px solid var(--border-card)",
        borderRadius: "var(--radius-md)",
        display: "flex",
        flexDirection: "column",
        gap: "var(--space-2)",
        transition: "border-color 180ms cubic-bezier(0.16, 1, 0.3, 1), transform 180ms cubic-bezier(0.16, 1, 0.3, 1)",
      }}
    >
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "var(--space-2)", flexWrap: "wrap" }}>
        <div style={{ display: "flex", alignItems: "center", gap: "var(--space-2)" }}>
          <Compass size={15} color="var(--gold-vivid)" aria-hidden="true" />
          <span {...bindSource?.("planet")} style={{ fontWeight: 600, fontSize: "var(--type-heading)", color: "var(--text-high)" }}>
            {props.planet}
          </span>
          {props.retrograde && (
            <span
              style={{
                fontSize: "var(--type-micro)",
                padding: "1px 7px",
                borderRadius: "var(--radius-pill)",
                background: "var(--amber-dim)",
                border: "1px solid rgba(245,158,11,0.3)",
                color: "var(--amber)",
                fontWeight: 600,
              }}
            >
              {isNe ? "वक्री" : "Vakri (R)"}
            </span>
          )}
        </div>
        {props.dignity?.trim() && (
          <span
            {...bindSource?.("dignity")}
            style={{
              fontSize: "var(--type-micro)",
              padding: "2px 9px",
              borderRadius: "var(--radius-pill)",
              background: palette.bg,
              border: `1px solid ${palette.border}`,
              color: palette.text,
              fontWeight: 600,
              textTransform: "capitalize",
            }}
          >
            {props.dignity}
          </span>
        )}
      </div>

      <div
        style={{
          display: "flex",
          alignItems: "center",
          gap: "var(--space-3)",
          flexWrap: "wrap",
          fontSize: "var(--type-small)",
          color: "var(--text-mid)",
          fontVariantNumeric: "tabular-nums",
        }}
      >
        <span {...bindSource?.("sign")}>
          {isNe ? "राशि" : "Sign"}: <strong style={{ color: "var(--text-high)" }}>{props.sign}</strong>
        </span>
        <span {...bindSource?.("house")}>
          {isNe ? "भाव" : "House"}: <strong style={{ color: "var(--gold-bright)" }}>{num(props.house)}</strong>
        </span>
        {props.degree?.trim() && (
          <span {...bindSource?.("degree")} style={{ fontFamily: "var(--font-mono)", fontSize: "var(--type-micro)" }}>
            {num(props.degree)}
          </span>
        )}
        {props.nakshatra?.trim() && (
          <span {...bindSource?.("nakshatra")}>
            {isNe ? "नक्षत्र" : "Nakshatra"}: <strong style={{ color: "var(--cyan-vivid)" }}>{props.nakshatra}</strong>
          </span>
        )}
      </div>

      {props.note?.trim() && (
        <p {...bindSource?.("note")} style={{ margin: 0, fontSize: "var(--type-small)", lineHeight: 1.6, color: "var(--text-mid)" }}>
          {props.note}
        </p>
      )}
    </div>
  );
};

export const GrahaCard = defineComponent({
  name: "GrahaCard",
  description:
    "Displays a Vedic planet (Graha) placement with sign, house, degree, dignity, nakshatra, and astrological note.",
  props: GrahaCardProps,
  component: GrahaCardView,
});

const DashaTimelineView: React.FC<ComponentRenderProps<z.infer<typeof DashaTimelineProps>>> = ({ props, bindSource }) => {
  const { lang, num } = useLanguage();
  const isNe = lang === "ne";
  const pct = Math.max(0, Math.min(100, props.progressPercent ?? 50));

  return (
    <div
      {...bindSource?.()}
      style={{
        padding: "var(--space-4)",
        background: "linear-gradient(135deg, var(--bg-card) 0%, var(--bg-elevated) 100%)",
        border: "1px solid var(--gold-border)",
        borderRadius: "var(--radius-md)",
        display: "flex",
        flexDirection: "column",
        gap: "var(--space-2)",
      }}
    >
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "var(--space-2)", flexWrap: "wrap" }}>
        <div style={{ display: "flex", alignItems: "center", gap: "var(--space-2)" }}>
          <Clock size={15} color="var(--gold-vivid)" aria-hidden="true" />
          <span style={{ fontWeight: 600, fontSize: "var(--type-heading)", color: "var(--gold-bright)" }}>
            <span {...bindSource?.("mahadasha")}>{props.mahadasha}</span>
            {props.antardasha ? (
              <>
                {" / "}
                <span {...bindSource?.("antardasha")}>{props.antardasha}</span>
              </>
            ) : null}{" "}
            {isNe ? "दशा" : "Dasha"}
          </span>
        </div>
        <span style={{ fontFamily: "var(--font-mono)", fontSize: "var(--type-micro)", color: "var(--text-mid)", fontVariantNumeric: "tabular-nums" }}>
          <span {...bindSource?.("startDate")}>{num(props.startDate)}</span> {" to "} <span {...bindSource?.("endDate")}>{num(props.endDate)}</span>
        </span>
      </div>

      <div
        style={{
          height: "6px",
          width: "100%",
          background: "var(--bg-void)",
          borderRadius: "var(--radius-pill)",
          overflow: "hidden",
          border: "1px solid var(--border-subtle)",
        }}
      >
        <div
          style={{
            height: "100%",
            width: `${pct}%`,
            background: "linear-gradient(90deg, var(--gold-deep), var(--gold-vivid))",
            borderRadius: "var(--radius-pill)",
            transition: "width 400ms cubic-bezier(0.16, 1, 0.3, 1)",
          }}
        />
      </div>

      <p {...bindSource?.("interpretation")} style={{ margin: 0, fontSize: "var(--type-small)", lineHeight: 1.6, color: "var(--text-mid)" }}>
        {props.interpretation}
      </p>
    </div>
  );
};

export const DashaTimeline = defineComponent({
  name: "DashaTimeline",
  description: "Shows the active Vimshottari Mahadasha and Antardasha window with dates and interpretation.",
  props: DashaTimelineProps,
  component: DashaTimelineView,
});

export const YogaBadge = defineComponent({
  name: "YogaBadge",
  description: "Highlights a classical Parashari Yoga or Dosha detected in the chart or referenced in scripture.",
  props: YogaBadgeProps,
  component: ({ props, bindSource }) => {
    const polarity = props.status || "auspicious";
    const styleMap = {
      auspicious: { bg: "var(--emerald-dim)", border: "rgba(16,185,129,0.28)", color: "var(--emerald)" },
      challenging: { bg: "var(--rose-dim)", border: "rgba(244,63,94,0.28)", color: "var(--rose)" },
      mixed: { bg: "var(--amber-dim)", border: "rgba(245,158,11,0.28)", color: "var(--amber)" },
    }[polarity];

    return (
      <div
        {...bindSource?.()}
        style={{
          padding: "var(--space-3) var(--space-4)",
          background: "var(--bg-card)",
          border: `1px solid ${styleMap.border}`,
          borderRadius: "var(--radius-md)",
          display: "flex",
          flexDirection: "column",
          gap: "var(--space-1)",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "var(--space-2)", flexWrap: "wrap" }}>
          <div style={{ display: "flex", alignItems: "center", gap: "var(--space-2)" }}>
            <Award size={14} color={styleMap.color} aria-hidden="true" />
            <span {...bindSource?.("name")} style={{ fontWeight: 600, fontSize: "var(--type-body)", color: "var(--text-high)" }}>
              {props.name}
            </span>
          </div>
          {props.category?.trim() && (
            <span
              {...bindSource?.("category")}
              style={{
                fontSize: "var(--type-micro)",
                padding: "1px 8px",
                borderRadius: "var(--radius-pill)",
                background: styleMap.bg,
                color: styleMap.color,
                fontWeight: 600,
              }}
            >
              {props.category}
            </span>
          )}
        </div>
        <p {...bindSource?.("effect")} style={{ margin: 0, fontSize: "var(--type-small)", lineHeight: 1.55, color: "var(--text-mid)" }}>
          {props.effect}
        </p>
        {props.source?.trim() && (
          <span {...bindSource?.("source")} style={{ fontSize: "var(--type-micro)", color: "var(--text-low)", fontStyle: "italic" }}>
            {props.source}
          </span>
        )}
      </div>
    );
  },
});

export const RemedyCard = defineComponent({
  name: "RemedyCard",
  description: "Displays a scriptural Vedic remedy (Upaya): mantra, charity, fasting, or deity worship.",
  props: RemedyCardProps,
  component: ({ props, bindSource }) => {
    return (
      <div
        {...bindSource?.()}
        style={{
          padding: "var(--space-4)",
          background: "var(--bg-card)",
          border: "1px solid var(--gold-border)",
          borderRadius: "var(--radius-md)",
          display: "flex",
          flexDirection: "column",
          gap: "var(--space-2)",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "var(--space-2)", flexWrap: "wrap" }}>
          <div style={{ display: "flex", alignItems: "center", gap: "var(--space-2)" }}>
            <Flame size={15} color="var(--gold-vivid)" aria-hidden="true" />
            <span {...bindSource?.("title")} style={{ fontWeight: 600, color: "var(--gold-bright)", fontSize: "var(--type-body)" }}>
              {props.title}
            </span>
          </div>
          {props.category?.trim() && (
            <span
              {...bindSource?.("category")}
              style={{
                fontSize: "var(--type-micro)",
                padding: "2px 8px",
                borderRadius: "var(--radius-pill)",
                background: "var(--gold-dim)",
                color: "var(--gold-vivid)",
                border: "1px solid var(--gold-border)",
                fontWeight: 600,
              }}
            >
              {props.category}
            </span>
          )}
        </div>

        {props.mantra?.trim() && (
          <div
            {...bindSource?.("mantra")}
            style={{
              padding: "var(--space-2) var(--space-3)",
              background: "var(--bg-input)",
              borderLeft: "2px solid var(--gold-primary)",
              borderRadius: "var(--radius-sm)",
              fontFamily: "var(--font-serif)",
              color: "var(--text-high)",
              fontSize: "var(--type-small)",
            }}
          >
            {props.mantra}
          </div>
        )}

        <p {...bindSource?.("instruction")} style={{ margin: 0, fontSize: "var(--type-small)", lineHeight: 1.6, color: "var(--text-mid)" }}>
          {props.instruction}
        </p>

        {props.timing && (
          <div {...bindSource?.("timing")} style={{ fontSize: "var(--type-micro)", color: "var(--cyan-vivid)" }}>
            {props.timing}
          </div>
        )}
      </div>
    );
  },
});

const ScriptureQuoteView: React.FC<ComponentRenderProps<z.infer<typeof ScriptureQuoteProps>>> = ({ props, bindSource }) => {
  const { num } = useLanguage();
  return (
    <blockquote
      {...bindSource?.()}
      style={{
        margin: 0,
        padding: "var(--space-3) var(--space-4)",
        background: "var(--bg-subtle)",
        borderLeft: "3px solid var(--gold-primary)",
        borderRadius: "0 var(--radius-sm) var(--radius-sm) 0",
        display: "flex",
        flexDirection: "column",
        gap: "var(--space-1)",
      }}
    >
      <div style={{ display: "flex", alignItems: "center", gap: "var(--space-2)", fontSize: "var(--type-micro)", color: "var(--gold-vivid)", fontWeight: 600 }}>
        <BookOpen size={13} aria-hidden="true" />
        <span {...bindSource?.("work")}>{props.work}</span>
        {props.chapter && <span {...bindSource?.("chapter")}>· {num(props.chapter)}</span>}
        {props.verse && <span {...bindSource?.("verse")}>· {num(props.verse)}</span>}
        {props.citationIndex != null && (
          <span style={{ marginLeft: "auto", color: "var(--cyan-vivid)", fontFamily: "var(--font-mono)" }}>
            [{num(props.citationIndex)}]
          </span>
        )}
      </div>
      <p {...bindSource?.("excerpt")} style={{ margin: 0, fontSize: "var(--type-small)", lineHeight: 1.55, color: "var(--text-high)" }}>
        {props.excerpt}
      </p>
    </blockquote>
  );
};

export const ScriptureQuote = defineComponent({
  name: "ScriptureQuote",
  description: "Cites a classical Jyotish treatise (e.g. Brihat Parashara Hora Shastra, Phaladeepika, Saravali).",
  props: ScriptureQuoteProps,
  component: ScriptureQuoteView,
});

const ScoreMeterView: React.FC<ComponentRenderProps<z.infer<typeof ScoreMeterProps>>> = ({ props, bindSource }) => {
  const { num } = useLanguage();
  const max = props.maxScore > 0 ? props.maxScore : 100;
  const pct = Math.max(0, Math.min(100, (props.score / max) * 100));
  const color = pct >= 70 ? "var(--emerald)" : pct >= 45 ? "var(--gold-vivid)" : "var(--rose)";

  return (
    <div
      {...bindSource?.()}
      style={{
        padding: "var(--space-3) var(--space-4)",
        background: "var(--bg-card)",
        border: "1px solid var(--border-card)",
        borderRadius: "var(--radius-md)",
        display: "flex",
        flexDirection: "column",
        gap: "var(--space-2)",
      }}
    >
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", fontSize: "var(--type-small)" }}>
        <span {...bindSource?.("label")} style={{ fontWeight: 600, color: "var(--text-high)" }}>
          {props.label}
        </span>
        <div style={{ display: "flex", alignItems: "center", gap: "var(--space-2)", fontVariantNumeric: "tabular-nums" }}>
          {props.verdict && (
            <span {...bindSource?.("verdict")} style={{ fontSize: "var(--type-micro)", color }}>
              {props.verdict}
            </span>
          )}
          <span style={{ fontFamily: "var(--font-mono)", fontWeight: 600, color: "var(--text-high)" }}>
            {num(props.score)} / {num(max)}
          </span>
        </div>
      </div>
      <div style={{ height: "6px", background: "var(--bg-void)", borderRadius: "var(--radius-pill)", overflow: "hidden" }}>
        <div
          style={{
            height: "100%",
            width: `${pct}%`,
            background: color,
            borderRadius: "var(--radius-pill)",
            transition: "width 400ms cubic-bezier(0.16, 1, 0.3, 1)",
          }}
        />
      </div>
    </div>
  );
};

export const ScoreMeter = defineComponent({
  name: "ScoreMeter",
  description: "Displays a quantitative astrological strength or compatibility score bar.",
  props: ScoreMeterProps,
  component: ScoreMeterView,
});

const SectionChildUnion = z.union([
  GrahaCard.ref,
  DashaTimeline.ref,
  YogaBadge.ref,
  RemedyCard.ref,
  ScriptureQuote.ref,
  ScoreMeter.ref,
]);

export const SectionBlock = defineComponent({
  name: "SectionBlock",
  description: "A structured thematic section with heading, prose explanation, and optional Vedic cards.",
  props: z.object({
    heading: z.string().describe("Section heading"),
    prose: z.string().describe("Clear astrological explanation in paragraphs"),
    items: z.array(SectionChildUnion).optional().describe("Optional nested Vedic cards, quotes, or meters"),
  }),
  component: ({ props, renderNode, bindSource }) => {
    return (
      <section
        {...bindSource?.()}
        style={{
          display: "flex",
          flexDirection: "column",
          gap: "var(--space-3)",
        }}
      >
        <h3
          {...bindSource?.("heading")}
          className="serif-section"
          style={{
            margin: 0,
            fontSize: "var(--type-heading)",
            color: "var(--gold-bright)",
            borderBottom: "1px solid var(--border-subtle)",
            paddingBottom: "var(--space-1)",
          }}
        >
          {props.heading.replace(/^#{1,6}\s*/, "")}
        </h3>
        {props.prose?.trim() && (
          <p {...bindSource?.("prose")} style={{ margin: 0, fontSize: "var(--type-body)", lineHeight: 1.65, color: "var(--text-high)", whiteSpace: "pre-line" }}>
            {props.prose}
          </p>
        )}
        {props.items && props.items.length > 0 && (
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))", gap: "var(--space-3)" }}>
            {renderNode(props.items)}
          </div>
        )}
      </section>
    );
  },
});

export const FollowUpChip = defineComponent({
  name: "FollowUpChip",
  description: "Clickable follow-up consultation question suggestion for the seeker.",
  props: FollowUpChipProps,
  component: ({ props, bindSource }) => {
    if (!props.question?.trim()) return null;
    return (
      <button
        {...bindSource?.()}
        type="button"
        data-openui-followup={props.question}
        className="chip"
        style={{
          display: "inline-flex",
          alignItems: "center",
          gap: "var(--space-1)",
          cursor: "pointer",
          textAlign: "left",
        }}
      >
        <span>{props.question}</span>
        <ArrowUpRight size={13} aria-hidden="true" />
      </button>
    );
  },
});

const RootChildUnion = z.union([
  SectionBlock.ref,
  GrahaCard.ref,
  DashaTimeline.ref,
  YogaBadge.ref,
  RemedyCard.ref,
  ScriptureQuote.ref,
  ScoreMeter.ref,
  FollowUpChip.ref,
]);

const VedicReadingProps = z.object({
  title: z.string().describe("Consultation title"),
  summary: z.string().describe("High-level dharmic synthesis summary"),
  lineageNote: z.string().optional().describe("Sidereal/Lahiri calculation lineage badge"),
  sections: z.array(RootChildUnion).describe("Ordered reading sections and interactive Vedic components"),
});

const VedicReadingView: React.FC<ComponentRenderProps<z.infer<typeof VedicReadingProps>>> = ({ props, renderNode, bindSource }) => {
  const { lang } = useLanguage();
  const isNe = lang === "ne";
  return (
    <div
      {...bindSource?.()}
      style={{
        display: "flex",
        flexDirection: "column",
        gap: "var(--space-4)",
      }}
    >
      <div
        style={{
          padding: "var(--space-3) var(--space-4)",
          background: "var(--gold-dim)",
          border: "1px solid var(--gold-border)",
          borderRadius: "var(--radius-md)",
          display: "flex",
          flexDirection: "column",
          gap: "var(--space-2)",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "var(--space-2)", flexWrap: "wrap" }}>
          <div style={{ display: "flex", alignItems: "center", gap: "var(--space-2)" }}>
            <BookOpen size={16} color="var(--gold-vivid)" aria-hidden="true" />
            <h2 {...bindSource?.("title")} className="serif-section" style={{ margin: 0, fontSize: "var(--type-section)", color: "var(--gold-bright)" }}>
              {props.title}
            </h2>
          </div>
          {props.lineageNote && (
            <span
              {...bindSource?.("lineageNote")}
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: "4px",
                fontSize: "var(--type-micro)",
                color: "var(--cyan-vivid)",
                background: "var(--cyan-dim)",
                border: "1px solid var(--cyan-border)",
                padding: "2px 8px",
                borderRadius: "var(--radius-pill)",
              }}
            >
              <ShieldCheck size={12} aria-hidden="true" />
              {props.lineageNote}
            </span>
          )}
        </div>
        {props.summary?.trim() && (
          <p {...bindSource?.("summary")} style={{ margin: 0, fontSize: "var(--type-body)", lineHeight: 1.6, color: "var(--text-high)" }}>
            {props.summary}
          </p>
        )}
      </div>

      <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-4)" }}>
        {renderNode(props.sections)}
      </div>

      <div style={{ fontSize: "var(--type-micro)", color: "var(--text-low)", fontStyle: "italic" }}>
        {isNe
          ? "नोट: यो वैदिक ज्योतिषीय विश्लेषण शास्त्रीय ग्रन्थहरूमा आधारित छ र कर्म-स्वाधीनता सहित मार्गदर्शनका लागि हो।"
          : "Note: Classical Jyotish synthesis grounded in scriptural principles; karma and conscious effort shape outcomes."}
      </div>
    </div>
  );
};

export const VedicReading = defineComponent({
  name: "VedicReading",
  description: "Root container for a complete structured Nakshatra Vedic consultation response.",
  props: VedicReadingProps,
  component: VedicReadingView,
});

export const nakshatraOpenUILibrary = createLibrary({
  root: "VedicReading",
  components: [
    VedicReading,
    SectionBlock,
    GrahaCard,
    DashaTimeline,
    YogaBadge,
    RemedyCard,
    ScriptureQuote,
    ScoreMeter,
    FollowUpChip,
  ],
});
