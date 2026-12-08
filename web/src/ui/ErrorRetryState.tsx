"use client";

import React from "react";
import { AlertCircle, RotateCcw } from "lucide-react";

interface Props {
  message: string;
  onRetry?: () => void;
}

export const ErrorRetryState: React.FC<Props> = ({ message, onRetry }) => {
  return (
    <div
      className="card"
      role="alert"
      style={{
        padding: "var(--space-6)",
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        gap: "var(--space-4)",
        flexWrap: "wrap",
        borderColor: "var(--border-subtle)",
      }}
    >
      <div style={{ display: "flex", alignItems: "center", gap: "10px", color: "var(--text-high)" }}>
        <AlertCircle size={18} color="var(--rose)" aria-hidden="true" />
        <span style={{ fontSize: "var(--type-small)" }}>{message}</span>
      </div>
      {onRetry && (
        <button type="button" onClick={onRetry} className="native-btn native-btn-accent">
          <RotateCcw size={13} aria-hidden="true" />
          <span>Retry</span>
        </button>
      )}
    </div>
  );
};
