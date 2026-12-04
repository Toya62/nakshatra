"use client";

import React, { useEffect, useState } from "react";
import { MoonStar, Search, BookOpen } from "lucide-react";
import { fetchSapanaFal, SapanaEntry } from "@/lib/api";
import { useLanguage } from "@/context/LanguageContext";

export const SapanaFalView: React.FC = () => {
  const { t, lang } = useLanguage();
  const isNe = lang === "ne";
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("all");
  const [entries, setEntries] = useState<SapanaEntry[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    const timer = setTimeout(() => {
      setLoading(true);
      fetchSapanaFal(query, category)
        .then((rows) => {
          if (active) setEntries(rows);
        })
        .catch(() => {
          if (active) setEntries([]);
        })
        .finally(() => {
          if (active) setLoading(false);
        });
    }, 150);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [query, category]);

  const categories = [
    { id: "all", label: t.sapanaFal.allCategories },
    { id: "auspicious", label: t.sapanaFal.auspicious },
    { id: "cautionary", label: t.sapanaFal.cautionary },
    { id: "spiritual", label: t.sapanaFal.spiritual },
    { id: "nature", label: t.sapanaFal.nature },
    { id: "animals", label: t.sapanaFal.animals },
    { id: "daily", label: t.sapanaFal.daily },
  ];

  const polarityBadge = (pol: SapanaEntry["polarity"]) => {
    if (pol === "auspicious") {
      return { bg: "var(--emerald-dim)", color: "var(--emerald)", label: t.sapanaFal.auspicious };
    }
    if (pol === "cautionary") {
      return { bg: "var(--rose-dim)", color: "var(--rose)", label: t.sapanaFal.cautionary };
    }
    return { bg: "var(--amber-dim)", color: "var(--amber)", label: isNe ? "मिश्रित" : "Mixed" };
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-5)" }}>
      <header style={{ borderBottom: "1px solid var(--border-subtle)", paddingBottom: "var(--space-4)" }}>
        <div style={{ display: "flex", alignItems: "center", gap: "var(--space-2)" }}>
          <MoonStar size={20} color="var(--gold-vivid)" aria-hidden="true" />
          <h2 className="serif-section" style={{ margin: 0, color: "var(--text-high)" }}>
            {t.sapanaFal.title}
          </h2>
        </div>
        <p style={{ margin: "6px 0 0", fontSize: "var(--type-small)", color: "var(--text-mid)" }}>
          {t.sapanaFal.subtitle}
        </p>
      </header>

      {/* Search + Category Filters */}
      <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-3)" }}>
        <div style={{ position: "relative", maxWidth: "460px", width: "100%" }}>
          <Search
            size={16}
            color="var(--text-low)"
            aria-hidden="true"
            style={{ position: "absolute", left: "12px", top: "50%", transform: "translateY(-50%)", pointerEvents: "none" }}
          />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={t.sapanaFal.searchPlaceholder}
            aria-label={t.sapanaFal.searchPlaceholder}
            style={{
              width: "100%",
              padding: "10px 14px 10px 38px",
              borderRadius: "var(--radius-md)",
              border: "1px solid var(--border-card)",
              background: "var(--bg-input)",
              color: "var(--text-high)",
              fontSize: "var(--type-small)",
            }}
          />
        </div>

        <div style={{ display: "flex", flexWrap: "wrap", gap: "var(--space-2)" }}>
          {categories.map((cat) => (
            <button
              key={cat.id}
              type="button"
              onClick={() => setCategory(cat.id)}
              className={`chip${category === cat.id ? " active" : ""}`}
            >
              {cat.label}
            </button>
          ))}
        </div>
      </div>

      {/* Results List (Editorial hairline rows) */}
      {loading ? (
        <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-2)" }}>
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="skeleton" style={{ height: "74px", borderRadius: "var(--radius-sm)" }} />
          ))}
        </div>
      ) : entries.length === 0 ? (
        <div style={{ padding: "var(--space-6)", textAlign: "center", color: "var(--text-mid)", border: "1px dashed var(--border-subtle)", borderRadius: "var(--radius-md)" }}>
          {t.sapanaFal.noResults}
        </div>
      ) : (
        <div style={{ borderTop: "1px solid var(--border-subtle)" }}>
          {entries.map((entry) => {
            const badge = polarityBadge(entry.polarity);
            return (
              <article
                key={entry.id}
                style={{
                  padding: "var(--space-4) 0",
                  borderBottom: "1px solid var(--border-subtle)",
                  display: "flex",
                  flexDirection: "column",
                  gap: "var(--space-1)",
                }}
              >
                <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "var(--space-2)", flexWrap: "wrap" }}>
                  <h3 style={{ margin: 0, fontSize: "var(--type-body)", fontWeight: 600, color: "var(--text-high)" }}>
                    {isNe ? entry.title_ne : entry.title_en}
                  </h3>
                  <div style={{ display: "flex", alignItems: "center", gap: "var(--space-2)" }}>
                    <span
                      style={{
                        fontSize: "var(--type-micro)",
                        padding: "2px 8px",
                        borderRadius: "var(--radius-pill)",
                        background: badge.bg,
                        color: badge.color,
                        fontWeight: 600,
                      }}
                    >
                      {badge.label}
                    </span>
                    <span style={{ fontSize: "var(--type-micro)", color: "var(--text-low)", display: "inline-flex", alignItems: "center", gap: "4px" }}>
                      <BookOpen size={11} aria-hidden="true" />
                      {entry.source}
                    </span>
                  </div>
                </div>
                <p style={{ margin: 0, fontSize: "var(--type-small)", color: "var(--text-mid)", lineHeight: 1.6 }}>
                  {isNe ? entry.meaning_ne : entry.meaning_en}
                </p>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
};
