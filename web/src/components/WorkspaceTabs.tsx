"use client";

import React, { useEffect, useRef, useState } from "react";
import { ChevronDown, Check } from "lucide-react";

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
  const pickerRef = useRef<HTMLDivElement | null>(null);
  const [pickerOpen, setPickerOpen] = useState(false);

  const isDense = tabs.length > 3;
  const activeItem = tabs.find((t) => t.id === activeTab) ?? tabs[0];

  useEffect(() => {
    if (!pickerOpen) return;
    const handleOutside = (e: MouseEvent) => {
      if (pickerRef.current && !pickerRef.current.contains(e.target as Node)) {
        setPickerOpen(false);
      }
    };
    const handleEsc = (e: KeyboardEvent) => {
      if (e.key === "Escape") setPickerOpen(false);
    };
    document.addEventListener("mousedown", handleOutside);
    document.addEventListener("keydown", handleEsc);
    return () => {
      document.removeEventListener("mousedown", handleOutside);
      document.removeEventListener("keydown", handleEsc);
    };
  }, [pickerOpen]);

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
    <>
      <div
        className={`workspace-tabs${isDense ? " workspace-tabs--dense" : " workspace-tabs--compact"}`}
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

      {isDense && activeItem && (
        <div className="mobile-subtab-picker" ref={pickerRef}>
          <button
            type="button"
            className="mobile-subtab-trigger"
            aria-expanded={pickerOpen}
            aria-haspopup="listbox"
            onClick={() => setPickerOpen((prev) => !prev)}
          >
            <span className="mobile-subtab-trigger-label">{activeItem.label}</span>
            <ChevronDown
              size={16}
              className={`mobile-subtab-chevron${pickerOpen ? " open" : ""}`}
              aria-hidden="true"
            />
          </button>
          {pickerOpen && (
            <div className="mobile-subtab-menu" role="listbox" aria-label={ariaLabel}>
              {tabs.map((tab) => {
                const active = tab.id === activeTab;
                return (
                  <button
                    key={tab.id}
                    type="button"
                    role="option"
                    aria-selected={active}
                    className={`mobile-subtab-option${active ? " active" : ""}`}
                    onClick={() => {
                      onChange(tab.id);
                      setPickerOpen(false);
                    }}
                  >
                    <span>{tab.label}</span>
                    {active && <Check size={14} aria-hidden="true" />}
                  </button>
                );
              })}
            </div>
          )}
        </div>
      )}
    </>
  );
});

WorkspaceTabs.displayName = "WorkspaceTabs";
