"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Bookmark, Plus, Trash2 } from "lucide-react";
import { BirthDataInput } from "@/lib/types";
import { useAuth } from "@/context/AuthContext";
import {
  SavedChartItem,
  deleteUserChart,
  fetchSavedCharts,
  saveUserChart,
} from "@/lib/api";

interface Props {
  birthData: BirthDataInput;
  onSelectChart: (data: BirthDataInput) => void;
}

export const SavedChartsBar: React.FC<Props> = ({ birthData, onSelectChart }) => {
  const { user, openAuthModal } = useAuth();
  const [charts, setCharts] = useState<SavedChartItem[]>([]);
  const [adding, setAdding] = useState(false);
  const [label, setLabel] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!user) {
      setCharts([]);
      return;
    }
    const items = await fetchSavedCharts();
    setCharts(items);
  }, [user]);

  useEffect(() => {
    load();
  }, [load]);

  if (!user) {
    return (
      <div
        className="card"
        style={{
          padding: "var(--space-2) var(--space-4)",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: "var(--space-3)",
          flexWrap: "wrap",
          fontSize: "var(--type-micro)",
          color: "var(--text-mid)",
        }}
      >
        <span style={{ display: "inline-flex", alignItems: "center", gap: "6px" }}>
          <Bookmark size={13} color="var(--gold-vivid)" aria-hidden="true" />
          Sign in to save and switch between birth charts across devices.
        </span>
        <button type="button" onClick={openAuthModal} className="native-btn native-btn-accent">
          Sign In
        </button>
      </div>
    );
  }

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    const defaultLabel =
      birthData.place_name || `${birthData.year}-${birthData.month}-${birthData.day}`;
    setSaving(true);
    setError(null);
    try {
      const created = await saveUserChart(label.trim() || defaultLabel, birthData);
      setCharts((prev) => [created, ...prev]);
      setLabel("");
      setAdding(false);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await deleteUserChart(id);
      setCharts((prev) => prev.filter((c) => c.id !== id));
    } catch {}
  };

  return (
    <div
      className="card"
      style={{
        padding: "var(--space-2) var(--space-4)",
        display: "flex",
        alignItems: "center",
        flexWrap: "wrap",
        gap: "var(--space-2)",
        fontSize: "var(--type-micro)",
      }}
      role="region"
      aria-label="Saved birth charts"
    >
      <span style={{ color: "var(--text-low)", display: "inline-flex", alignItems: "center", gap: "5px", marginRight: "4px" }}>
        <Bookmark size={12} color="var(--gold-vivid)" aria-hidden="true" /> My Charts:
      </span>

      {charts.map((c) => (
        <div
          key={c.id}
          style={{
            display: "inline-flex",
            alignItems: "center",
            border: "1px solid var(--gold-border)",
            borderRadius: "var(--radius-sm)",
            background: "var(--bg-subtle)",
            overflow: "hidden",
          }}
        >
          <button
            type="button"
            onClick={() => onSelectChart(c.birth)}
            className="native-btn"
            style={{ border: "none", borderRadius: 0, padding: "4px 8px" }}
            title={`Load ${c.label}`}
          >
            {c.label}
          </button>
          <button
            type="button"
            onClick={() => handleDelete(c.id)}
            aria-label={`Delete ${c.label}`}
            className="native-btn"
            style={{ border: "none", borderRadius: 0, padding: "4px 6px", color: "var(--text-low)" }}
          >
            <Trash2 size={11} aria-hidden="true" />
          </button>
        </div>
      ))}

      {adding ? (
        <form onSubmit={handleSave} style={{ display: "inline-flex", alignItems: "center", gap: "6px" }}>
          <input
            type="text"
            value={label}
            onChange={(e) => setLabel(e.target.value)}
            placeholder={birthData.place_name || "Chart label"}
            className="obs-input"
            style={{ padding: "4px 8px", width: "160px", fontSize: "var(--type-micro)" }}
            autoFocus
          />
          <button type="submit" disabled={saving} className="native-btn native-btn-accent">
            {saving ? "Saving..." : "Save"}
          </button>
          <button type="button" onClick={() => setAdding(false)} className="native-btn">
            Cancel
          </button>
        </form>
      ) : (
        <button
          type="button"
          onClick={() => setAdding(true)}
          className="native-btn native-btn-accent"
          style={{ marginLeft: "auto" }}
        >
          <Plus size={12} aria-hidden="true" /> Save Current Chart
        </button>
      )}

      {error && <span style={{ color: "var(--rose)" }}>{error}</span>}
    </div>
  );
};
