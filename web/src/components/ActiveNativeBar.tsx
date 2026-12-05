"use client";

import React from "react";
import { Edit3, FileText, X } from "lucide-react";
import { BirthDataInput, ChartData } from "@/lib/types";
import { useLanguage } from "@/context/LanguageContext";
import { formatDateByLang, formatNumber } from "@/lib/i18n/formatters";

interface Props {
  birthData: BirthDataInput;
  chartData: ChartData | null;
  isEditing?: boolean;
  onEditBirth: () => void;
  onOpenCheena: () => void;
}

export const ActiveNativeBar: React.FC<Props> = ({
  birthData,
  chartData,
  isEditing = false,
  onEditBirth,
  onOpenCheena,
}) => {
  const { t, lang } = useLanguage();
  const isNe = lang === "ne";

  const moon = chartData?.planets.find((p) => p.name === "Moon");
  const currentMd = chartData?.dashas?.current_md?.lord;
  const currentAd = chartData?.dashas?.current_ad?.lord;

  const dateStr = formatDateByLang(birthData.year, birthData.month, birthData.day, lang);
  const timeStr = `${formatNumber(String(birthData.hour).padStart(2, "0"), lang)}:${formatNumber(
    String(birthData.minute).padStart(2, "0"),
    lang
  )}`;

  const signLabel = (s: string) => t.zodiac.signs[s as keyof typeof t.zodiac.signs] ?? s;
  const planetLabel = (p: string) => t.planets.names[p as keyof typeof t.planets.names] ?? p;
  const nakLabel = (n: string) => t.nakshatras[n as keyof typeof t.nakshatras] ?? n;

  return (
    <div className="active-native-bar" role="region" aria-label={isNe ? "सक्रिय जन्म विवरण" : "Active native summary"}>
      <div className="active-native-facts">
        <span className="native-place">
          {birthData.place_name || `${birthData.latitude.toFixed(2)}, ${birthData.longitude.toFixed(2)}`}
        </span>
        <span className="native-sep" aria-hidden="true">·</span>
        <span className="tabular-nums">{dateStr} {timeStr}</span>

        {chartData && (
          <>
            <span className="native-sep" aria-hidden="true">·</span>
            <span>
              <strong className="native-k">{isNe ? "लग्न" : "Lagna"}:</strong>{" "}
              {signLabel(chartData.ascendant.sign)}
            </span>
          </>
        )}

        {moon && (
          <>
            <span className="native-sep" aria-hidden="true">·</span>
            <span>
              <strong className="native-k">{isNe ? "चन्द्र" : "Moon"}:</strong>{" "}
              {signLabel(moon.sign)} ({nakLabel(moon.nakshatra)})
            </span>
          </>
        )}

        {currentMd && (
          <>
            <span className="native-sep" aria-hidden="true">·</span>
            <span>
              <strong className="native-k">{isNe ? "दशा" : "Dasha"}:</strong>{" "}
              {planetLabel(currentMd)}
              {currentAd ? ` / ${planetLabel(currentAd)}` : ""}
            </span>
          </>
        )}
      </div>

      <div className="active-native-actions">
        <button
          type="button"
          onClick={onEditBirth}
          className={`native-btn${isEditing ? " native-btn-accent" : ""}`}
          aria-expanded={isEditing}
        >
          {isEditing ? <X size={13} aria-hidden="true" /> : <Edit3 size={13} aria-hidden="true" />}
          <span>{isEditing ? (isNe ? "बन्द" : "Close") : (isNe ? "विवरण सम्पादन" : "Edit Birth")}</span>
        </button>
        <button type="button" onClick={onOpenCheena} className="native-btn native-btn-accent">
          <FileText size={13} aria-hidden="true" />
          <span>{isNe ? "चिना PDF" : "Cheena PDF"}</span>
        </button>
      </div>
    </div>
  );
};
