"use client";

import React from "react";
import { BirthDataInput, ChartData } from "@/lib/types";
import { useLanguage } from "@/context/LanguageContext";
import { WorkspaceTabs, WorkspaceTabItem } from "@/components/WorkspaceTabs";
import { DashaView } from "@/components/DashaView";
import { TransitsView } from "@/components/TransitsView";

interface Props {
  subTab: string;
  onSubTabChange: (tab: string) => void;
  birthData: BirthDataInput;
  chartData: ChartData | null;
  onNavigateToKundali: () => void;
}

export const TimingWorkspace: React.FC<Props> = ({
  subTab,
  onSubTabChange,
  birthData,
  chartData,
  onNavigateToKundali,
}) => {
  const { lang } = useLanguage();
  const isNe = lang === "ne";

  const tabs: WorkspaceTabItem[] = [
    { id: "dasha", label: isNe ? "दशा प्रणाली (विंशोत्तरी / योगिनी)" : "Dasha Systems" },
    { id: "transits", label: isNe ? "हालको गोचर र साढे साती" : "Live Gochar & Sade Sati" },
  ];

  const activeSub = tabs.some((t) => t.id === subTab) ? subTab : "dasha";

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-4)" }}>
      <div style={{ borderBottom: "1px solid var(--border-subtle)" }}>
        <WorkspaceTabs
          tabs={tabs}
          activeTab={activeSub}
          onChange={onSubTabChange}
          ariaLabel={isNe ? "दशा र गोचर" : "Dasha and Gochar"}
        />
      </div>

      {activeSub === "dasha" && (
        <DashaView
          dashas={chartData?.dashas}
          birth={birthData}
          chart={chartData}
          onNavigateToChart={onNavigateToKundali}
        />
      )}

      {activeSub === "transits" && (
        <TransitsView birth={birthData} onNavigateToChart={onNavigateToKundali} />
      )}
    </div>
  );
};
