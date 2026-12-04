"use client";

import React from "react";
import { Calendar } from "lucide-react";
import { useLanguage } from "@/context/LanguageContext";
import { KundaliIcon, DashaIcon, MatchingIcon, ConsultationIcon } from "@/components/VedicIcons";
import type { WorkspaceId } from "@/lib/workspaceRouting";

interface Props {
  activeWorkspace: WorkspaceId;
  onWorkspaceChange: (workspace: WorkspaceId) => void;
}

export const BottomNav: React.FC<Props> = ({ activeWorkspace, onWorkspaceChange }) => {
  const { lang } = useLanguage();
  const isNe = lang === "ne";

  const items: { id: WorkspaceId; label: string; Icon: React.ElementType }[] = [
    { id: "today", label: isNe ? "पात्रो" : "Today", Icon: Calendar },
    { id: "kundali", label: isNe ? "कुण्डली" : "Kundali", Icon: KundaliIcon },
    { id: "timing", label: isNe ? "दशा" : "Timing", Icon: DashaIcon },
    { id: "milan", label: isNe ? "मिलान" : "Milan", Icon: MatchingIcon },
    { id: "consult", label: isNe ? "परामर्श" : "Consult", Icon: ConsultationIcon },
  ];

  return (
    <nav className="mobile-bottom-nav" aria-label="Mobile bottom navigation">
      {items.map(({ id, label, Icon }) => {
        const isActive = activeWorkspace === id;
        return (
          <button
            key={id}
            type="button"
            onClick={() => onWorkspaceChange(id)}
            aria-current={isActive ? "page" : undefined}
            className={`mobile-bottom-nav-btn${isActive ? " active" : ""}`}
          >
            <Icon size={18} strokeWidth={isActive ? 2.2 : 1.8} aria-hidden="true" />
            <span>{label}</span>
          </button>
        );
      })}
    </nav>
  );
};
