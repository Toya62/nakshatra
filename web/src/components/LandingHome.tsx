"use client";

import React, { useEffect, useState } from "react";
import {
  ArrowRight,
  Calendar,
  Check,
  Compass,
  Heart,
  Lock,
  ShieldCheck,
  Sparkles,
  Sun,
} from "lucide-react";
import { BirthDataInput, ChartData, PanchangaData } from "@/lib/types";
import { fetchPanchanga } from "@/lib/api";
import { BirthForm } from "./BirthForm";
import { NorthIndianChart } from "./NorthIndianChart";
import { Eyebrow, FaqAccordion } from "@/ui";
import { useLanguage } from "@/context/LanguageContext";
import { useAuth } from "@/context/AuthContext";
import { WorkspaceId } from "@/lib/workspaceRouting";

interface Props {
  birthData: BirthDataInput;
  sampleChart: ChartData | null;
  loadingChart: boolean;
  onSubmitBirth: (data: BirthDataInput) => void;
  onLoadSample: () => void;
  onNavigateWorkspace: (workspace: WorkspaceId, subTab?: string) => void;
  onOpenLegal: () => void;
}

export const LandingHome: React.FC<Props> = ({
  birthData,
  sampleChart,
  loadingChart,
  onSubmitBirth,
  onLoadSample,
  onNavigateWorkspace,
  onOpenLegal,
}) => {
  const { lang } = useLanguage();
  const { openPricingModal } = useAuth();
  const isNe = lang === "ne";
  const [panchanga, setPanchanga] = useState<PanchangaData | null>(null);

  useEffect(() => {
    let active = true;
    const now = new Date();
    const dateStr = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
    const timeStr = `${String(now.getHours()).padStart(2, "0")}:${String(now.getMinutes()).padStart(2, "0")}`;
    fetchPanchanga(
      dateStr,
      timeStr,
      birthData.latitude || 27.7172,
      birthData.longitude || 85.324,
      birthData.timezone || "Asia/Kathmandu",
    )
      .then((data) => {
        if (active) setPanchanga(data);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [birthData.latitude, birthData.longitude, birthData.timezone]);

  const faqItems = isNe
    ? [
        {
          question: "नक्षत्रको गणना कसरी गरिन्छ?",
          answer: "सबै ग्रह, भाव, षोडशवर्ग र दशा Swiss Ephemeris (JHora Lahiri अयनांश) बाट सिधै गणना गरिन्छ।",
        },
        {
          question: "के प्रयोग गर्न खाता खोल्नुपर्छ?",
          answer: "पर्दैन। कुण्डली, पञ्चाङ्ग, राशिफल, दशा र नमूना चार्ट बिना साइन-इन नै निःशुल्क हेर्न सकिन्छ।",
        },
        {
          question: "मेरो जन्म विवरण कहाँ सुरक्षित रहन्छ?",
          answer: "अतिथि प्रयोगमा तपाईंको विवरण ब्राउजरमै रहन्छ। साइन-इन गरेपछि मात्र सुरक्षित चार्ट खातामा राखिन्छ।",
        },
        {
          question: "प्रो (Pro) योजनामा के थपिन्छ?",
          answer: "षड्बल, भावबल, के.पी. (KP) कस्प र सिग्निफिकेटर, विस्तृत दशा, चिना PDF र दैनिक १०० AI परामर्श।",
        },
      ]
    : [
        {
          question: "How are Nakshatra charts calculated?",
          answer: "Every longitude, divisional chart, Shadbala, KP cusp, and Dasha is computed deterministically via Swiss Ephemeris (JHora Lahiri ayanamsa).",
        },
        {
          question: "Do I need an account to try it?",
          answer: "No. You can generate charts, inspect D1–D60 vargas, check daily Panchanga and Rashifal, and load a sample chart without signing in.",
        },
        {
          question: "Is my birth data private?",
          answer: "Guest charts stay in your browser. Charts are only stored on your account when you explicitly sign in and save them.",
        },
        {
          question: "What does Pro unlock?",
          answer: "Full Shadbala and Bhavabala tables, KP cusps and significators, extended Yogini/Tribhagi dashas, Cheena PDF export, and 100 AI readings per day.",
        },
      ];

  const whatYouGet = isNe
    ? [
        { title: "कुण्डली", desc: "D1–D60 वर्ग, षड्बल, भाव चलित, के.पी. र अष्टकवर्ग।", icon: Compass, ws: "kundali" as WorkspaceId },
        { title: "समय र दशा", desc: "विंशोत्तरी, योगिनी, त्रिभागी दशा र गोचर साढेसाती।", icon: Calendar, ws: "timing" as WorkspaceId },
        { title: "मिलान", desc: "३६ गुण अष्टकूट र मङ्गल दोष परिहार विश्लेषण।", icon: Heart, ws: "milan" as WorkspaceId },
        { title: "AI परामर्श", desc: "बृहत् पाराशर होरा शास्त्र र फलदीपिकामा आधारित उत्तर।", icon: Sparkles, ws: "consult" as WorkspaceId },
      ]
    : [
        { title: "Kundali", desc: "D1–D60 Vargas, Shadbala, Bhava Chalit, KP cusps, and Ashtakavarga.", icon: Compass, ws: "kundali" as WorkspaceId },
        { title: "Timing", desc: "Vimshottari, Yogini & Tribhagi Dashas plus dated Sade Sati windows.", icon: Calendar, ws: "timing" as WorkspaceId },
        { title: "Milan", desc: "36-point Ashtakoota compatibility with placement-verified Kuja checks.", icon: Heart, ws: "milan" as WorkspaceId },
        { title: "Consult", desc: "Scripture-grounded AI readings citing your exact chart placements.", icon: Sparkles, ws: "consult" as WorkspaceId },
      ];

  const steps = isNe
    ? [
        { n: "01", title: "जन्म विवरण राख्नुहोस्", desc: "मिति, समय र स्थान (BS वा AD) छान्नुहोस् वा नमूना कुण्डली लोड गर्नुहोस्।" },
        { n: "02", title: "शुद्ध गणना हेर्नुहोस्", desc: "D1, D9, ग्रह स्थिति, अष्टकवर्ग र सक्रिय दशा तुरुन्तै खुल्छन्।" },
        { n: "03", title: "गहिरो विश्लेषण लिनुहोस्", desc: "षड्बल, के.पी. र शास्त्रीय AI परामर्शबाट स्पष्ट निर्णय गर्नुहोस्।" },
      ]
    : [
        { n: "01", title: "Enter birth details", desc: "Pick date, time, and birthplace (AD or BS), or click Load Sample Chart." },
        { n: "02", title: "Inspect verified math", desc: "D1 & D9 charts, planetary degrees, Ashtakavarga, and active Dashas open immediately." },
        { n: "03", title: "Explore deeper layers", desc: "Review Shadbala, KP cusps, transit windows, and scripture-grounded AI guidance." },
      ];

  const proFeatures = isNe
    ? [
        "षड्बल र भावबल शक्ति तालिका",
        "के.पी. (KP) कस्प र सिग्निफिकेटर",
        "योगिनी र त्रिभागी विस्तृत दशा",
        "प्रिन्ट-रेडी चिना (PDF) र दैनिक १०० AI परामर्श",
      ]
    : [
        "Shadbala & Bhavabala strength breakdowns",
        "KP house cusps, sub-lords & significators",
        "Extended Yogini & Tribhagi Dashas + dated Sade Sati windows",
        "Cheena PDF export & 100 AI consultations per day",
      ];

  return (
    <div className="view-stack" style={{ gap: "var(--space-8)" }}>
      {/* Above-the-fold Two-Column Hero */}
      <section className="landing-hero-grid" aria-label={isNe ? "जन्म कुण्डली सुरुवात" : "Birth Chart Calculator"}>
        <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-4)", minWidth: 0 }}>
          <div>
            <Eyebrow>{isNe ? "वैदिक पञ्चाङ्ग र कुण्डली" : "Vedic Ephemeris & Jyotish"}</Eyebrow>
            <h1
              style={{
                fontFamily: "var(--font-serif)",
                fontSize: "clamp(1.75rem, 2.8vw, 2.45rem)",
                fontWeight: 700,
                lineHeight: 1.15,
                color: "var(--text-high)",
                margin: "8px 0 10px",
              }}
            >
              {isNe
                ? "गहन वैदिक ज्योतिष, प्रमाणित गणनासहित।"
                : "Depth-first Vedic Astrology, verified to the arcminute."}
            </h1>
            <p style={{ margin: 0, fontSize: "var(--type-small)", color: "var(--text-mid)", maxWidth: "56ch" }}>
              {isNe
                ? "लग्न, नवांश, षड्बल, के.पी. र विंशोत्तरी दशा — बिना साइन-इन तुरुन्तै हेर्नुहोस्।"
                : "KP, Shadbala, Bhava Chalit, Ashtakavarga, and Vimshottari Dashas computed via Swiss Ephemeris — free to try with no sign-up."}
            </p>
          </div>

          <BirthForm
            initialData={birthData}
            onSubmit={onSubmitBirth}
            onLoadSample={onLoadSample}
            loading={loadingChart}
          />
        </div>

        <div className="card" style={{ padding: "var(--space-4)", display: "flex", flexDirection: "column", gap: "var(--space-3)" }}>
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "8px" }}>
            <Eyebrow>{isNe ? "प्रत्यक्ष नमूना D1" : "Live Sample D1"}</Eyebrow>
            <span className="badge badge-gold">
              {sampleChart ? `${sampleChart.ascendant.sign} Lagna` : "Kathmandu"}
            </span>
          </div>
          {sampleChart ? (
            <NorthIndianChart chart={sampleChart} varga="D1" size={440} />
          ) : (
            <div className="skeleton" style={{ height: "360px", borderRadius: "var(--radius-md)" }} />
          )}
        </div>
      </section>

      {/* Slim One-Line Daily Panchanga Strip */}
      <section className="panchanga-strip" aria-label={isNe ? "आजको पञ्चाङ्ग" : "Today's Panchanga"}>
        <div style={{ display: "flex", alignItems: "center", flexWrap: "wrap", gap: "var(--space-3)" }}>
          <span className="eyebrow">
            <Sun size={14} aria-hidden="true" />
            <span>{isNe ? "आजको पञ्चाङ्ग" : "Today's Panchanga"}</span>
          </span>
          {panchanga ? (
            <span style={{ color: "var(--text-high)", fontWeight: 500 }}>
              {panchanga.tithi?.name} · {panchanga.nakshatra?.name}
              {panchanga.sunrise_time && panchanga.sunset_time
                ? ` · ${panchanga.sunrise_time} / ${panchanga.sunset_time}`
                : ""}
            </span>
          ) : (
            <span style={{ color: "var(--text-mid)" }}>
              {isNe ? "काठमाडौं मानक समय अनुसार दैनिक पञ्चाङ्ग उपलब्ध छ।" : "Daily Tithi, Nakshatra, Sunrise & Sunset ready."}
            </span>
          )}
        </div>
        <button
          type="button"
          className="btn-ghost"
          onClick={() => onNavigateWorkspace("today", "panchanga")}
          style={{ display: "inline-flex", alignItems: "center", gap: "6px", color: "var(--accent)", fontWeight: 600 }}
        >
          <span>{isNe ? "पूरा पञ्चाङ्ग हेर्नुहोस्" : "Full Panchanga"}</span>
          <ArrowRight size={14} aria-hidden="true" />
        </button>
      </section>

      {/* Trust Strip */}
      <section className="trust-strip" aria-label={isNe ? "विश्वसनीयता" : "Trust highlights"}>
        {[
          { icon: ShieldCheck, text: isNe ? "Swiss Ephemeris शुद्ध गणना" : "Swiss Ephemeris verified" },
          { icon: Lock, text: isNe ? "तपाईंको विवरण गोप्य रहन्छ" : "Private in your browser" },
          { icon: Compass, text: isNe ? "नेपाली र English दुवै भाषा" : "Bilingual EN / नेपाली" },
          { icon: Sparkles, text: isNe ? "साइन-इन बिना निःशुल्क प्रयास" : "No sign-up needed to try" },
        ].map((item) => (
          <div key={item.text} style={{ display: "flex", alignItems: "center", gap: "8px", fontSize: "var(--type-small)", color: "var(--text-high)", fontWeight: 500 }}>
            <item.icon size={16} color="var(--accent)" aria-hidden="true" style={{ flexShrink: 0 }} />
            <span>{item.text}</span>
          </div>
        ))}
      </section>

      {/* What You Get */}
      <section style={{ display: "flex", flexDirection: "column", gap: "var(--space-4)" }}>
        <div>
          <Eyebrow>{isNe ? "मुख्य सुविधाहरू" : "What you get"}</Eyebrow>
          <h2 className="serif-section" style={{ margin: "6px 0 0", color: "var(--text-high)" }}>
            {isNe ? "एउटै ठाउँमा सम्पूर्ण ज्योतिष" : "Complete Jyotish in one workspace"}
          </h2>
        </div>
        <div className="feature-grid-4">
          {whatYouGet.map((card) => (
            <div key={card.title} className="card" style={{ padding: "var(--space-5)", display: "flex", flexDirection: "column", gap: "var(--space-2)" }}>
              <card.icon size={20} color="var(--accent)" aria-hidden="true" />
              <h3 style={{ margin: "4px 0 0", fontSize: "var(--type-heading)", color: "var(--text-high)" }}>{card.title}</h3>
              <p style={{ margin: 0, fontSize: "var(--type-small)", color: "var(--text-mid)", lineHeight: 1.5 }}>{card.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* How It Works */}
      <section style={{ display: "flex", flexDirection: "column", gap: "var(--space-4)" }}>
        <div>
          <Eyebrow>{isNe ? "कसरी काम गर्छ" : "How it works"}</Eyebrow>
          <h2 className="serif-section" style={{ margin: "6px 0 0", color: "var(--text-high)" }}>
            {isNe ? "तीन सरल चरण" : "Three steps to your chart"}
          </h2>
        </div>
        <div className="steps-grid-3">
          {steps.map((s) => (
            <div key={s.n} className="card" style={{ padding: "var(--space-5)" }}>
              <span className="data-mono" style={{ color: "var(--accent)", fontWeight: 700 }}>{s.n}</span>
              <h3 style={{ margin: "6px 0 6px", fontSize: "var(--type-heading)", color: "var(--text-high)" }}>{s.title}</h3>
              <p style={{ margin: 0, fontSize: "var(--type-small)", color: "var(--text-mid)", lineHeight: 1.5 }}>{s.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Premium Teaser */}
      <section className="card" style={{ padding: "var(--space-6)", display: "flex", flexWrap: "wrap", alignItems: "center", justifyContent: "space-between", gap: "var(--space-6)" }}>
        <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-3)", maxWidth: "620px" }}>
          <Eyebrow>{isNe ? "नक्षत्र प्रो" : "Nakshatra Pro"}</Eyebrow>
          <h2 className="serif-section" style={{ margin: 0, color: "var(--text-high)" }}>
            {isNe ? "व्यावसायिक ज्योतिष तहहरू खोल्नुहोस्" : "Unlock professional calculation depth"}
          </h2>
          <ul style={{ listStyle: "none", display: "grid", gap: "8px", margin: 0, padding: 0 }}>
            {proFeatures.map((feat) => (
              <li key={feat} style={{ display: "flex", alignItems: "center", gap: "8px", fontSize: "var(--type-small)", color: "var(--text-mid)" }}>
                <Check size={15} color="var(--emerald)" aria-hidden="true" style={{ flexShrink: 0 }} />
                <span>{feat}</span>
              </li>
            ))}
          </ul>
        </div>
        <button type="button" onClick={openPricingModal} className="btn-primary btn-pill">
          {isNe ? "योजनाहरू हेर्नुहोस्" : "View Plans"}
        </button>
      </section>

      {/* FAQ */}
      <section style={{ display: "flex", flexDirection: "column", gap: "var(--space-4)" }}>
        <div>
          <Eyebrow>{isNe ? "प्रायः सोधिने प्रश्नहरू" : "FAQ"}</Eyebrow>
          <h2 className="serif-section" style={{ margin: "6px 0 0", color: "var(--text-high)" }}>
            {isNe ? "सामान्य जिज्ञासाहरू" : "Common questions"}
          </h2>
        </div>
        <FaqAccordion items={faqItems} />
      </section>

      {/* Four-Column Footer */}
      <footer className="site-footer-grid">
        <div>
          <div className="serif-section" style={{ fontSize: "1.1rem", color: "var(--text-high)" }}>NAKSHATRA</div>
          <p style={{ margin: "8px 0 0", fontSize: "var(--type-small)", color: "var(--text-mid)", maxWidth: "34ch" }}>
            {isNe
              ? "Swiss Ephemeris र शास्त्रीय ज्योतिषमा आधारित द्विभाषी कुण्डली इन्जिन।"
              : "Depth-first Vedic astrology powered by Swiss Ephemeris and classical Jyotish texts."}
          </p>
        </div>
        <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
          <strong style={{ fontSize: "var(--type-small)", color: "var(--text-high)" }}>{isNe ? "सेवाहरू" : "Workspaces"}</strong>
          <button type="button" className="btn-ghost" style={{ justifyContent: "flex-start", padding: 0 }} onClick={() => onNavigateWorkspace("kundali")}>Kundali</button>
          <button type="button" className="btn-ghost" style={{ justifyContent: "flex-start", padding: 0 }} onClick={() => onNavigateWorkspace("timing")}>Dasha &amp; Gochar</button>
          <button type="button" className="btn-ghost" style={{ justifyContent: "flex-start", padding: 0 }} onClick={() => onNavigateWorkspace("milan")}>Milan</button>
          <button type="button" className="btn-ghost" style={{ justifyContent: "flex-start", padding: 0 }} onClick={() => onNavigateWorkspace("consult")}>AI Consult</button>
        </div>
        <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
          <strong style={{ fontSize: "var(--type-small)", color: "var(--text-high)" }}>{isNe ? "उपकरणहरू" : "Tools"}</strong>
          <button type="button" className="btn-ghost" style={{ justifyContent: "flex-start", padding: 0 }} onClick={() => onNavigateWorkspace("today", "panchanga")}>Panchanga</button>
          <button type="button" className="btn-ghost" style={{ justifyContent: "flex-start", padding: 0 }} onClick={() => onNavigateWorkspace("today", "rashifal")}>Rashifal</button>
          <button type="button" className="btn-ghost" style={{ justifyContent: "flex-start", padding: 0 }} onClick={() => onNavigateWorkspace("today", "calendar")}>Nepali Patro</button>
        </div>
        <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
          <strong style={{ fontSize: "var(--type-small)", color: "var(--text-high)" }}>{isNe ? "जानकारी" : "About"}</strong>
          <button type="button" className="btn-ghost" style={{ justifyContent: "flex-start", padding: 0 }} onClick={openPricingModal}>Nakshatra Pro</button>
          <button type="button" className="btn-ghost" style={{ justifyContent: "flex-start", padding: 0 }} onClick={onOpenLegal}>
            {isNe ? "कानूनी र लाइसेन्स" : "Licensing & Sources"}
          </button>
        </div>
      </footer>
    </div>
  );
};
