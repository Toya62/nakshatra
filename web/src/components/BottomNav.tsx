"use client";

import React from "react";
import { Calendar, Menu } from "lucide-react";
import { useLanguage } from "@/context/LanguageContext";
import { KundaliIcon, DashaIcon, ConsultationIcon } from "@/components/VedicIcons";
import type { TabId } from "@/components/Sidebar";

interface Props {
  activeTab: TabId;
  onTabChange: (tab: TabId) => void;
  onOpenMore: () => void;
}

export const BottomNav: React.FC<Props> = ({ activeTab, onTabChange, onOpenMore }) => {
  const { t, lang } = useLanguage();
  const isNe = lang === "ne";

  const items: { id: TabId | "more"; label: string; Icon: React.ElementType }[] = [
    { id: "chart", label: isNe ? "कुण्डली" : "Kundali", Icon: KundaliIcon },
    { id: "calendar", label: isNe ? "पात्रो" : "Patro", Icon: Calendar },
    { id: "dasha", label: isNe ? "दशा" : "Dasha", Icon: DashaIcon },
    { id: "consult", label: isNe ? "परामर्श" : "Consult", Icon: ConsultationIcon },
    { id: "more", label: t.nav.more, Icon: Menu },
  ];

  return (
    <nav className="mobile-bottom-nav" aria-label="Mobile bottom navigation">
      {items.map(({ id, label, Icon }) => {
        const isActive = id !== "more" && activeTab === id;
        return (
          <button
            key={id}
            type="button"
            onClick={() => (id === "more" ? onOpenMore() : onTabChange(id))}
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
