"use client";

import React, { useState, useRef } from "react";
import { ChartData } from "@/lib/types";
import { NorthIndianChart } from "@/components/NorthIndianChart";
import { exportPngToFile, exportSvgToFile } from "@/lib/chartExport";
import { useLanguage } from "@/context/LanguageContext";
import { Download, Layers, Check, Image as ImageIcon } from "lucide-react";

interface Props {
  chart: ChartData;
  selectedVarga: string;
  onVargaChange: (varga: string) => void;
  showVargaSelector?: boolean;
  size?: number;
}

const VARGAS = [
  "D1", "D2", "D3", "D4", "D7", "D9", "D10", "D12",
  "D16", "D20", "D24", "D27", "D30", "D40", "D45", "D60",
];

export const KundaliView: React.FC<Props> = ({
  chart,
  selectedVarga,
  onVargaChange,
  showVargaSelector = true,
  size = 520,
}) => {
  const { lang } = useLanguage();
  const [exporting, setExporting] = useState<"png" | "svg" | null>(null);
  const [exportSuccess, setExportSuccess] = useState(false);
  const svgRef = useRef<SVGSVGElement | null>(null);

  const handleExport = async (format: "png" | "svg") => {
    if (!svgRef.current) return;
    setExporting(format);
    const filename = `nakshatra_${selectedVarga.toLowerCase()}_chart`;

    try {
      if (format === "png") {
        await exportPngToFile(svgRef.current, filename, 2);
      } else {
        exportSvgToFile(svgRef.current, filename);
      }
      setExportSuccess(true);
      setTimeout(() => setExportSuccess(false), 2000);
    } catch (err) {
      console.error("Failed to export chart:", err);
    } finally {
      setExporting(null);
    }
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-2)", width: "100%", maxWidth: `${size}px` }}>
      {/* Single Compact Chart Toolbar: Quick Vargas + Dropdown on left, PNG/SVG on right */}
      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: "var(--space-2)",
          flexWrap: "wrap",
        }}
        aria-label="Divisional chart controls"
      >
        {showVargaSelector ? (
          <div style={{ display: "flex", alignItems: "center", gap: "6px" }}>
            {(["D1", "D9", "D10"] as const).map((v) => (
              <button
                key={v}
                type="button"
                onClick={() => onVargaChange(v)}
                className={`chip${selectedVarga === v ? " active" : ""}`}
                style={{ padding: "3px 9px", fontSize: "var(--type-micro)" }}
                aria-pressed={selectedVarga === v}
              >
                {v}
              </button>
            ))}
            <select
              aria-label="Select divisional chart"
              value={selectedVarga}
              onChange={(e) => onVargaChange(e.target.value)}
              className="native-btn"
              style={{ fontSize: "var(--type-micro)", padding: "3px 8px", width: "auto" }}
            >
              {VARGAS.map((v) => (
                <option key={v} value={v}>
                  {v}
                </option>
              ))}
            </select>
          </div>
        ) : (
          <span className="badge badge-gold">{selectedVarga}</span>
        )}

        <div style={{ display: "flex", alignItems: "center", gap: "4px" }}>
          <button
            type="button"
            onClick={() => handleExport("png")}
            disabled={exporting !== null}
            className="btn-ghost"
            style={{
              fontSize: "var(--type-micro)",
              padding: "4px 8px",
              display: "inline-flex",
              alignItems: "center",
              gap: "4px",
              borderRadius: "var(--radius-sm)",
            }}
            title="Export high-resolution PNG"
          >
            {exportSuccess ? (
              <Check size={12} color="var(--emerald)" />
            ) : (
              <ImageIcon size={12} color="var(--gold-vivid)" />
            )}
            {exporting === "png" ? "Saving..." : "PNG"}
          </button>

          <button
            type="button"
            onClick={() => handleExport("svg")}
            disabled={exporting !== null}
            className="btn-ghost"
            style={{
              fontSize: "var(--type-micro)",
              padding: "4px 8px",
              display: "inline-flex",
              alignItems: "center",
              gap: "4px",
              borderRadius: "var(--radius-sm)",
            }}
            title="Export vector SVG"
          >
            <Download size={12} color="var(--cyan-vivid)" />
            {exporting === "svg" ? "Saving..." : "SVG"}
          </button>
        </div>
      </div>

      {/* Render North Indian Chart */}
      <NorthIndianChart ref={svgRef} chart={chart} varga={selectedVarga} size={size} />
    </div>
  );
};
