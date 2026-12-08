"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { Bookmark, Edit3, FileText, Plus, Sparkles, Trash2, X } from "lucide-react";
import { BirthDataInput, ChartData } from "@/lib/types";
import { useLanguage } from "@/context/LanguageContext";
import { useAuth } from "@/context/AuthContext";
import { formatDateByLang, formatNumber } from "@/lib/i18n/formatters";
import {
  SavedChartItem,
  deleteUserChart,
  fetchSavedCharts,
  saveUserChart,
} from "@/lib/api";

interface Props {
  birthData: BirthDataInput;
  chartData: ChartData | null;
  isEditing?: boolean;
  onEditBirth: () => void;
  onOpenCheena: () => void;
  onOpenConsult?: () => void;
  onSelectChart?: (data: BirthDataInput) => void;
}

export const ActiveNativeBar: React.FC<Props> = ({
  birthData,
  chartData,
  isEditing = false,
  onEditBirth,
  onOpenCheena,
  onOpenConsult,
  onSelectChart,
}) => {
  const { t, lang } = useLanguage();
  const { user, openAuthModal } = useAuth();
  const isNe = lang === "ne";

  const [savedCharts, setSavedCharts] = useState<SavedChartItem[]>([]);
  const [selectedSavedId, setSelectedSavedId] = useState<string>("");
  const [addingSave, setAddingSave] = useState(false);
  const [saveLabel, setSaveLabel] = useState("");
  const [saving, setSaving] = useState(false);
  const autoLoadedUserRef = useRef<string | null>(null);

  const loadSaved = useCallback(async () => {
    if (!user) {
      setSavedCharts([]);
      setSelectedSavedId("");
      autoLoadedUserRef.current = null;
      return;
    }
    const items = await fetchSavedCharts();
    setSavedCharts(items);
    if (items.length > 0 && autoLoadedUserRef.current !== user.id && onSelectChart) {
      autoLoadedUserRef.current = user.id;
      setSelectedSavedId(items[0].id);
      onSelectChart(items[0].birth);
    }
  }, [user, onSelectChart]);

  useEffect(() => {
    loadSaved();
  }, [loadSaved]);

  const handleQuickSave = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!user) {
      openAuthModal();
      return;
    }
    if (!addingSave) {
      setSaveLabel(birthData.place_name || `${birthData.year}-${birthData.month}-${birthData.day}`);
      setAddingSave(true);
      return;
    }
    const finalLabel =
      saveLabel.trim() || birthData.place_name || `${birthData.year}-${birthData.month}-${birthData.day}`;
    setSaving(true);
    try {
      const created = await saveUserChart(finalLabel, birthData);
      setSavedCharts((prev) => [created, ...prev]);
      setSelectedSavedId(created.id);
      setAddingSave(false);
      setSaveLabel("");
    } catch {
      // Silently ignore transient save error
    } finally {
      setSaving(false);
    }
  };

  const handleDeleteSelected = async () => {
    if (!selectedSavedId) return;
    try {
      await deleteUserChart(selectedSavedId);
      setSavedCharts((prev) => prev.filter((c) => c.id !== selectedSavedId));
      setSelectedSavedId("");
    } catch {
      // Ignore transient error
    }
  };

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
        {user && savedCharts.length > 0 && onSelectChart && (
          <>
            <select
              aria-label={isNe ? "सुरक्षित कुण्डली छान्नुहोस्" : "Switch saved chart"}
              value={selectedSavedId}
              onChange={(e) => {
                const id = e.target.value;
                setSelectedSavedId(id);
                const found = savedCharts.find((c) => c.id === id);
                if (found) onSelectChart(found.birth);
              }}
              className="native-btn"
              style={{ maxWidth: "160px", paddingRight: "20px" }}
            >
              <option value="" disabled>
                {isNe ? `मेरो कुण्डली (${savedCharts.length})` : `My Charts (${savedCharts.length})`}
              </option>
              {savedCharts.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.label}
                </option>
              ))}
            </select>
            {selectedSavedId && (
              <button
                type="button"
                onClick={handleDeleteSelected}
                className="native-btn"
                aria-label={isNe ? "छानिएको कुण्डली मेटाउनुहोस्" : "Delete selected chart"}
                title={isNe ? "मेटाउनुहोस्" : "Delete selected chart"}
                style={{ color: "var(--rose)" }}
              >
                <Trash2 size={13} aria-hidden="true" />
              </button>
            )}
          </>
        )}

        {addingSave ? (
          <form onSubmit={handleQuickSave} style={{ display: "inline-flex", alignItems: "center", gap: "4px" }}>
            <input
              type="text"
              value={saveLabel}
              onChange={(e) => setSaveLabel(e.target.value)}
              placeholder={isNe ? "कुण्डली नाम..." : "Chart name..."}
              className="obs-input"
              style={{ width: "130px", padding: "4px 8px", fontSize: "var(--type-micro)" }}
              autoFocus
            />
            <button type="submit" disabled={saving} className="native-btn native-btn-accent">
              {saving ? "..." : (isNe ? "थप्नुहोस्" : "Save")}
            </button>
            <button
              type="button"
              onClick={() => setAddingSave(false)}
              className="native-btn"
              aria-label={isNe ? "रद्द" : "Cancel"}
            >
              <X size={13} aria-hidden="true" />
            </button>
          </form>
        ) : (
          <button
            type="button"
            onClick={() => handleQuickSave()}
            disabled={saving}
            className="native-btn"
            title={user ? (isNe ? "नयाँ कुण्डली थप्नुहोस्" : "Save / append current chart") : (isNe ? "कुण्डली सुरक्षित गर्न साइन इन गर्नुहोस्" : "Sign in to save charts")}
          >
            {user ? <Plus size={13} aria-hidden="true" /> : <Bookmark size={13} aria-hidden="true" />}
            <span>{user ? (isNe ? "थप्नुहोस्" : "Save") : (isNe ? "कुण्डली सुरक्षित" : "Save Chart")}</span>
          </button>
        )}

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
        {onOpenConsult && (
          <button type="button" onClick={onOpenConsult} className="native-btn native-btn-accent">
            <Sparkles size={13} aria-hidden="true" />
            <span>{isNe ? "AI परामर्श" : "Ask AI"}</span>
          </button>
        )}
      </div>
    </div>
  );
};
