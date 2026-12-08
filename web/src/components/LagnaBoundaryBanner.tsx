"use client";

import React, { useState } from "react";
import { AlertTriangle, ChevronDown, ChevronUp, RotateCcw } from "lucide-react";
import { BirthDataInput, ChartData } from "@/lib/types";
import {
  SIGN_PROFILES,
  detectLagnaBoundary,
  shiftBirthMinutes,
} from "@/lib/lagnaBoundary";

interface Props {
  chartData: ChartData | null;
  birthData: BirthDataInput;
  onTestBirthTime: (data: BirthDataInput) => void;
  onEditBirth: () => void;
}

export const LagnaBoundaryBanner: React.FC<Props> = ({
  chartData,
  birthData,
  onTestBirthTime,
  onEditBirth,
}) => {
  const [expanded, setExpanded] = useState(false);

  if (!chartData?.ascendant) return null;
  const info = detectLagnaBoundary(
    chartData.ascendant.sign,
    chartData.ascendant.degree_in_sign,
  );
  if (!info) return null;

  const curProfile = SIGN_PROFILES[info.currentSign];
  const adjProfile = SIGN_PROFILES[info.adjacentSign];
  const shiftLabel = info.shiftMinutes > 0 ? `+${info.shiftMinutes} min` : `${info.shiftMinutes} min`;

  return (
    <div
      className="card"
      role="region"
      aria-label="Lagna boundary warning"
      style={{
        padding: "var(--space-3) var(--space-4)",
        borderColor: "var(--gold-border)",
        borderLeft: "3px solid var(--gold-primary)",
        display: "flex",
        flexDirection: "column",
        gap: "var(--space-3)",
      }}
    >
      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          flexWrap: "wrap",
          gap: "var(--space-2)",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: "8px", fontSize: "var(--type-small)" }}>
          <AlertTriangle size={15} color="var(--gold-vivid)" aria-hidden="true" />
          <span style={{ color: "var(--text-high)" }}>
            <strong>Boundary Detected:</strong> {info.currentSign} Ascendant at{" "}
            <span className="tabular-nums">{info.degreeInSign.toFixed(2)}°</span> (only{" "}
            <span className="tabular-nums">{info.distanceDeg}°</span> from {info.adjacentSign}).
          </span>
        </div>

        <button
          type="button"
          onClick={() => setExpanded((v) => !v)}
          className="native-btn native-btn-accent"
          aria-expanded={expanded}
        >
          {expanded ? <ChevronUp size={13} aria-hidden="true" /> : <ChevronDown size={13} aria-hidden="true" />}
          <span>{expanded ? "Close Check" : "Quick 2-Sign Check"}</span>
        </button>
      </div>

      {expanded && (
        <div
          style={{
            borderTop: "1px solid var(--border-subtle)",
            paddingTop: "var(--space-3)",
            display: "flex",
            flexDirection: "column",
            gap: "var(--space-3)",
          }}
        >
          <p style={{ fontSize: "var(--type-micro)", color: "var(--text-mid)", margin: 0 }}>
            A birth-time uncertainty of 4 to 8 minutes shifts your Ascendant and all 12 house cusps. Compare which Lagna profile matches your life pattern:
          </p>

          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(230px, 1fr))",
              gap: "var(--space-3)",
            }}
          >
            <div className="card" style={{ padding: "var(--space-3)", borderColor: "var(--gold-border)" }}>
              <div style={{ fontWeight: 700, fontSize: "var(--type-small)", color: "var(--gold-vivid)" }}>
                Current: {info.currentSign} Lagna ({curProfile?.lord})
              </div>
              <div style={{ fontSize: "var(--type-micro)", color: "var(--text-high)", marginTop: "4px" }}>
                {curProfile?.temperament}
              </div>
              <div style={{ fontSize: "var(--type-micro)", color: "var(--text-low)", marginTop: "4px" }}>
                Natural focus: {curProfile?.careerFocus}
              </div>
            </div>

            <div className="card" style={{ padding: "var(--space-3)" }}>
              <div style={{ fontWeight: 700, fontSize: "var(--type-small)", color: "var(--text-high)" }}>
                Adjacent: {info.adjacentSign} Lagna ({adjProfile?.lord})
              </div>
              <div style={{ fontSize: "var(--type-micro)", color: "var(--text-mid)", marginTop: "4px" }}>
                {adjProfile?.temperament}
              </div>
              <div style={{ fontSize: "var(--type-micro)", color: "var(--text-low)", marginTop: "4px" }}>
                Natural focus: {adjProfile?.careerFocus}
              </div>
            </div>
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: "var(--space-2)", flexWrap: "wrap" }}>
            <button
              type="button"
              onClick={() => onTestBirthTime(shiftBirthMinutes(birthData, info.shiftMinutes))}
              className="native-btn native-btn-accent"
            >
              <RotateCcw size={12} aria-hidden="true" />
              <span>Preview {info.adjacentSign} ({shiftLabel})</span>
            </button>
            <button type="button" onClick={onEditBirth} className="native-btn">
              Adjust Birth Time Manually
            </button>
          </div>
        </div>
      )}
    </div>
  );
};
