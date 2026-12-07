"use client";

import React, { useRef } from "react";

export interface WorkspaceTabItem {
  id: string;
  label: string;
}

interface Props {
  tabs: WorkspaceTabItem[];
  activeTab: string;
  onChange: (tabId: string) => void;
  ariaLabel?: string;
}

export const WorkspaceTabs: React.FC<Props> = React.memo(({
  tabs,
  activeTab,
  onChange,
  ariaLabel = "Workspace sections",
}) => {
  const tabRefs = useRef<(HTMLButtonElement | null)[]>([]);

  const handleKeyDown = (e: React.KeyboardEvent<HTMLButtonElement>, idx: number) => {
    if (tabs.length === 0) return;
    let nextIdx: number | null = null;
    if (e.key === "ArrowRight") nextIdx = (idx + 1) % tabs.length;
    else if (e.key === "ArrowLeft") nextIdx = (idx - 1 + tabs.length) % tabs.length;
    else if (e.key === "Home") nextIdx = 0;
    else if (e.key === "End") nextIdx = tabs.length - 1;
    if (nextIdx !== null) {
      e.preventDefault();
      onChange(tabs[nextIdx].id);
      tabRefs.current[nextIdx]?.focus();
    }
  };

  return (
    <div
      className="workspace-tabs"
      role="tablist"
      aria-orientation="horizontal"
      aria-label={ariaLabel}
    >
      {tabs.map((tab, idx) => {
        const active = tab.id === activeTab;
        return (
          <button
            key={tab.id}
            ref={(el) => {
              tabRefs.current[idx] = el;
            }}
            type="button"
            role="tab"
            tabIndex={active ? 0 : -1}
            aria-selected={active}
            onClick={() => onChange(tab.id)}
            onKeyDown={(e) => handleKeyDown(e, idx)}
            className={`workspace-tab${active ? " active" : ""}`}
          >
            {tab.label}
          </button>
        );
      })}
    </div>
  );
});

WorkspaceTabs.displayName = "WorkspaceTabs";
