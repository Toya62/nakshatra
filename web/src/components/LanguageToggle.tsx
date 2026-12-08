"use client";

import React from "react";
import { useLanguage } from "@/context/LanguageContext";

export const LanguageToggle: React.FC = () => {
  const { lang, setLang } = useLanguage();

  return (
    <div
      role="group"
      aria-label="Language switch"
      style={{
        display: "inline-flex",
        alignItems: "center",
        padding: "3px",
        height: "34px",
        borderRadius: "var(--radius-md)",
        background: "var(--bg-subtle)",
        border: "1px solid var(--border-subtle)",
        gap: "2px",
        userSelect: "none",
      }}
    >
      <button
        type="button"
        onClick={() => setLang("en")}
        aria-pressed={lang === "en"}
        title="English"
        style={{
          height: "26px",
          padding: "0 10px",
          borderRadius: "calc(var(--radius-md) - 3px)",
          border: "none",
          cursor: "pointer",
          fontSize: "var(--type-micro)",
          fontWeight: lang === "en" ? 700 : 500,
          letterSpacing: "0.04em",
          background: lang === "en" ? "var(--gold-primary)" : "transparent",
          color: lang === "en" ? "#090d16" : "var(--text-mid)",
          transition: "background 0.16s ease, color 0.16s ease",
        }}
      >
        EN
      </button>
      <button
        type="button"
        onClick={() => setLang("ne")}
        aria-pressed={lang === "ne"}
        title="नेपाली (Nepali)"
        style={{
          height: "26px",
          padding: "0 10px",
          borderRadius: "calc(var(--radius-md) - 3px)",
          border: "none",
          cursor: "pointer",
          fontSize: "var(--type-micro)",
          fontWeight: lang === "ne" ? 700 : 500,
          letterSpacing: "0.04em",
          background: lang === "ne" ? "var(--gold-primary)" : "transparent",
          color: lang === "ne" ? "#090d16" : "var(--text-mid)",
          transition: "background 0.16s ease, color 0.16s ease",
        }}
      >
        NE
      </button>
    </div>
  );
};
