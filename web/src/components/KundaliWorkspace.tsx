"use client";

import React, { useState } from "react";
import { Printer } from "lucide-react";
import { BirthDataInput, ChartData } from "@/lib/types";
import { useLanguage } from "@/context/LanguageContext";
import { WorkspaceTabs, WorkspaceTabItem } from "@/components/WorkspaceTabs";
import { KundaliView } from "@/components/KundaliView";
import { PlanetsTable } from "@/components/PlanetsTable";
import { AshtakavargaView } from "@/components/AshtakavargaView";
import { YogasView } from "@/components/YogasView";
import { SpecialLagnasView } from "@/components/SpecialLagnasView";
import { ChakraView } from "@/components/ChakraView";
import { VarshaphalView } from "@/components/VarshaphalView";
import { ShadbalaView } from "@/components/ShadbalaView";
import { KpView } from "@/components/KpView";
import { BhavaChalitView } from "@/components/BhavaChalitView";
import { VARGA_NAMES } from "@/lib/varga";

interface Props {
  subTab: string;
  onSubTabChange: (tab: string) => void;
  birthData: BirthDataInput;
  chartData: ChartData | null;
  loadingChart: boolean;
  chartError: string | null;
  selectedVarga: string;
  onVargaChange: (varga: string) => void;
  onPrintCheena: () => void;
}

export const KundaliWorkspace: React.FC<Props> = ({
  subTab,
  onSubTabChange,
  birthData,
  chartData,
  loadingChart,
  chartError,
  selectedVarga,
  onVargaChange,
  onPrintCheena,
}) => {
  const { lang } = useLanguage();
  const isNe = lang === "ne";

  const rightVarga = selectedVarga === "D9" ? "D10" : "D9";

  const tabs: WorkspaceTabItem[] = [
    { id: "overview", label: isNe ? `${selectedVarga} + ${rightVarga} र ग्रह` : `${selectedVarga} + ${rightVarga} & Grahas` },
    { id: "shadbala", label: isNe ? "षड्बल" : "Shadbala" },
    { id: "bhava-chalit", label: isNe ? "भाव चलित" : "Bhava Chalit" },
    { id: "kp", label: isNe ? "के.पी. (KP)" : "KP Sub-Lords" },
    { id: "ashtakavarga", label: isNe ? "अष्टकवर्ग" : "Ashtakavarga" },
    { id: "yogas", label: isNe ? "योगहरू" : "Yogas" },
    { id: "special-lagnas", label: isNe ? "विशेष लग्न" : "Special Lagnas" },
    { id: "chakra", label: isNe ? "चक्र" : "Chakras" },
    { id: "varshaphal", label: isNe ? "वर्षफल" : "Varshaphal" },
    { id: "cheena", label: isNe ? "चिना (PDF)" : "Cheena (PDF)" },
  ];

  const activeSub = tabs.some((t) => t.id === subTab) ? subTab : "overview";

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-4)" }}>
      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: "var(--space-3)",
          flexWrap: "wrap",
          borderBottom: "1px solid var(--border-subtle)",
        }}
      >
        <WorkspaceTabs
          tabs={tabs}
          activeTab={activeSub}
          onChange={onSubTabChange}
          ariaLabel={isNe ? "कुण्डली खण्डहरू" : "Kundali sections"}
        />
      </div>

      {!chartData && loadingChart && !chartError && (
        <div className="card" style={{ padding: "var(--space-5)", color: "var(--text-mid)" }}>
          {isNe ? "जन्म कुण्डली गणना हुँदैछ..." : "Calculating natal chart..."}
        </div>
      )}

      {chartData && activeSub === "overview" && (
        <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-5)" }}>
          {/* Authentic Side-by-Side D1 Lagna + Independent Right-Chart Varga */}
          <div className="dual-chart-grid">
            <div className="card" style={{ padding: "var(--space-4)" }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px", minHeight: "34px", marginBottom: "var(--space-2)" }}>
                <span className="serif-section" style={{ fontSize: "0.95rem", color: "var(--gold-bright)", whiteSpace: "nowrap" }}>
                  {selectedVarga === "D1"
                    ? (isNe ? "लग्न कुण्डली (D1)" : "Lagna Chart (D1)")
                    : (isNe ? `विभागीय कुण्डली (${selectedVarga})` : `Divisional Chart (${selectedVarga})`)}
                </span>
                <span className="badge badge-gold" style={{ fontSize: "var(--type-micro)", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis", maxWidth: "56%" }}>
                  {VARGA_NAMES[selectedVarga] || selectedVarga}
                </span>
              </div>
              <KundaliView
                chart={chartData}
                selectedVarga={selectedVarga}
                onVargaChange={onVargaChange}
                size={480}
              />
            </div>

            <div className="card" style={{ padding: "var(--space-4)" }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "8px", minHeight: "34px", marginBottom: "var(--space-2)" }}>
                <span className="serif-section" style={{ fontSize: "0.95rem", color: "var(--gold-bright)", whiteSpace: "nowrap" }}>
                  {rightVarga === "D9"
                    ? (isNe ? "नवांश कुण्डली (D9)" : "Navamsha Chart (D9)")
                    : (isNe ? `तुलना कुण्डली (${rightVarga})` : `Comparison (${rightVarga})`)}
                </span>
                <span className="badge badge-gold" style={{ fontSize: "var(--type-micro)", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis", maxWidth: "56%" }}>
                  {VARGA_NAMES[rightVarga] || rightVarga}
                </span>
              </div>
              <KundaliView
                chart={chartData}
                selectedVarga={rightVarga}
                onVargaChange={onVargaChange}
                showVargaSelector={false}
                size={480}
              />
            </div>
          </div>

          <PlanetsTable chart={chartData} varga={selectedVarga} />
        </div>
      )}

      {chartData && activeSub === "shadbala" && <ShadbalaView chart={chartData} />}

      {chartData && activeSub === "bhava-chalit" && <BhavaChalitView chart={chartData} />}

      {chartData && activeSub === "kp" && <KpView chart={chartData} />}

      {chartData && activeSub === "ashtakavarga" && (
        <AshtakavargaView ashtakavarga={chartData.ashtakavarga} />
      )}

      {chartData && activeSub === "yogas" && <YogasView birth={birthData} />}

      {chartData && activeSub === "special-lagnas" && <SpecialLagnasView birth={birthData} />}

      {chartData && activeSub === "chakra" && <ChakraView birth={birthData} />}

      {chartData && activeSub === "varshaphal" && <VarshaphalView birth={birthData} />}

      {chartData && activeSub === "cheena" && (
        <div className="card" style={{ padding: "var(--space-5)", display: "flex", flexDirection: "column", gap: "var(--space-4)" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "var(--space-3)" }}>
            <div>
              <h2 className="serif-section" style={{ fontSize: "1.15rem", color: "var(--gold-bright)", margin: 0 }}>
                {isNe ? "जन्म चिना / प्रिन्टयोग्य कुण्डली" : "Janma Cheena / Printable Horoscope"}
              </h2>
              <p style={{ margin: "4px 0 0", color: "var(--text-mid)", fontSize: "var(--type-small)" }}>
                {isNe
                  ? `${birthData.place_name || "स्थान"} • ${birthData.year}-${String(birthData.month).padStart(2, "0")}-${String(birthData.day).padStart(2, "0")} • लग्न: ${chartData.ascendant.sign}`
                  : `${birthData.place_name || "Birthplace"} • ${birthData.year}-${String(birthData.month).padStart(2, "0")}-${String(birthData.day).padStart(2, "0")} • Lagna: ${chartData.ascendant.sign}`}
              </p>
            </div>
            <button
              type="button"
              onClick={onPrintCheena}
              className="native-btn native-btn-accent"
            >
              <Printer size={14} aria-hidden="true" />
              <span>{isNe ? "चिना प्रिन्ट / PDF सेभ गर्नुहोस्" : "Print / Save Cheena PDF"}</span>
            </button>
          </div>
          <p style={{ margin: 0, color: "var(--text-mid)", fontSize: "var(--type-small)" }}>
            {isNe
              ? "माथिको बटन थिच्दा ब्राउजरको प्रिन्ट संवाद खुल्नेछ, जहाँबाट 'Save as PDF' छनोट गरी पारम्परिक चिना डाउनलोड गर्न सकिन्छ।"
              : "Clicking Print opens your browser print dialog formatted for a traditional Janma Cheena sheet. Choose 'Save as PDF' to export."}
          </p>
        </div>
      )}
    </div>
  );
};
