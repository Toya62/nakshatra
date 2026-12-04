"use client";

import React from "react";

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
  return (
    <div className="workspace-tabs" role="tablist" aria-label={ariaLabel}>
      {tabs.map((tab) => {
        const active = tab.id === activeTab;
        return (
          <button
            key={tab.id}
            type="button"
            role="tab"
            aria-selected={active}
            onClick={() => onChange(tab.id)}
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
