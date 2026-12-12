"use client";

import React from "react";
import { BirthDataInput } from "@/lib/types";
import { useLanguage } from "@/context/LanguageContext";
import { WorkspaceTabs, WorkspaceTabItem } from "@/components/WorkspaceTabs";
import { CalendarView } from "@/components/CalendarView";
import { PanchangaView } from "@/components/PanchangaView";
import { MuhurthaView } from "@/components/MuhurthaView";
import { RashiFalView } from "@/components/RashiFalView";

interface Props {
  subTab: string;
  onSubTabChange: (tab: string) => void;
  birthData: BirthDataInput;
  hasChart: boolean;
}

export const TodayWorkspace: React.FC<Props> = ({
  subTab,
  onSubTabChange,
  birthData,
  hasChart,
}) => {
  const { lang } = useLanguage();
  const isNe = lang === "ne";

  const tabs: WorkspaceTabItem[] = [
    { id: "patro", label: isNe ? "नेपाली पात्रो" : "Nepali Patro" },
    { id: "panchanga", label: isNe ? "दैनिक पञ्चाङ्ग" : "Daily Panchanga" },
    { id: "muhurtha", label: isNe ? "मुहूर्त र होरा" : "Muhurta & Hora" },
    { id: "rashi-fal", label: isNe ? "दैनिक राशिफल" : "Rashi Fal" },
  ];

  const activeSub = tabs.some((t) => t.id === subTab) ? subTab : "patro";

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-4)" }}>
      <div className="workspace-tabs-bar" style={{ borderBottom: "1px solid var(--border-subtle)" }}>
        <WorkspaceTabs
          tabs={tabs}
          activeTab={activeSub}
          onChange={onSubTabChange}
          ariaLabel={isNe ? "आज र पात्रो" : "Today and Patro"}
        />
      </div>

      {activeSub === "patro" && (
        <div className="today-bento-grid">
          <CalendarView
            defaultLat={birthData.latitude}
            defaultLon={birthData.longitude}
            defaultTz={birthData.timezone}
          />
          <PanchangaView
            defaultLat={birthData.latitude}
            defaultLon={birthData.longitude}
            defaultTz={birthData.timezone}
          />
        </div>
      )}

      {activeSub === "panchanga" && (
        <PanchangaView
          defaultLat={birthData.latitude}
          defaultLon={birthData.longitude}
          defaultTz={birthData.timezone}
        />
      )}

      {activeSub === "muhurtha" && (
        <MuhurthaView
          defaultLat={birthData.latitude}
          defaultLon={birthData.longitude}
          defaultTz={birthData.timezone}
          birth={birthData}
        />
      )}

      {activeSub === "rashi-fal" && (
        <RashiFalView birth={hasChart ? birthData : undefined} />
      )}
    </div>
  );
};
