"use client";

import React, { useState } from "react";
import { BirthDataInput, getBirthKey } from "@/lib/types";
import { useLanguage } from "@/context/LanguageContext";
import { WorkspaceTabs, WorkspaceTabItem } from "@/components/WorkspaceTabs";
import { ConsultationView } from "@/components/ConsultationView";
import { RemediesView } from "@/components/RemediesView";
import { SapanaFalView } from "@/components/SapanaFalView";

interface Props {
  subTab: string;
  onSubTabChange: (tab: string) => void;
  birthData: BirthDataInput;
  hasChart: boolean;
}

export const ConsultWorkspace: React.FC<Props> = ({
  subTab,
  onSubTabChange,
  birthData,
  hasChart,
}) => {
  const { lang } = useLanguage();
  const isNe = lang === "ne";
  const [pendingQuestion, setPendingQuestion] = useState<string | null>(null);

  const tabs: WorkspaceTabItem[] = [
    { id: "ask", label: isNe ? "AI ज्योतिष परामर्श" : "AI Consultation" },
    { id: "remedies", label: isNe ? "उपाय र लाल किताब" : "Remedies & Upayas" },
    { id: "sapana-fal", label: isNe ? "सपना फल" : "Sapana Fal" },
  ];

  const activeSub = tabs.some((t) => t.id === subTab) ? subTab : "ask";

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-4)" }}>
      <div style={{ borderBottom: "1px solid var(--border-subtle)" }}>
        <WorkspaceTabs
          tabs={tabs}
          activeTab={activeSub}
          onChange={onSubTabChange}
          ariaLabel={isNe ? "परामर्श र उपाय" : "Consult and Upaya"}
        />
      </div>

      {activeSub === "ask" && (
        <ConsultationView
          key={getBirthKey(hasChart ? birthData : undefined)}
          birth={hasChart ? birthData : undefined}
          initialQuestion={pendingQuestion}
          onInitialQuestionConsumed={() => setPendingQuestion(null)}
        />
      )}

      {activeSub === "remedies" && (
        <RemediesView
          birth={hasChart ? birthData : undefined}
          onConsultClick={(prompt) => {
            setPendingQuestion(prompt);
            onSubTabChange("ask");
          }}
        />
      )}

      {activeSub === "sapana-fal" && <SapanaFalView />}
    </div>
  );
};
