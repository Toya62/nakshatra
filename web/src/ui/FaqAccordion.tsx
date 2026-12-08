"use client";

import React, { useId, useState } from "react";
import { ChevronDown } from "lucide-react";

export interface FaqItem {
  question: string;
  answer: string;
}

interface FaqAccordionProps {
  items: ReadonlyArray<FaqItem>;
  defaultOpenIndex?: number | null;
}

export const FaqAccordion: React.FC<FaqAccordionProps> = ({
  items,
  defaultOpenIndex = 0,
}) => {
  const baseId = useId();
  const [openIndex, setOpenIndex] = useState<number | null>(defaultOpenIndex);

  return (
    <div className="accordion">
      {items.map((item, idx) => {
        const isOpen = openIndex === idx;
        const panelId = `${baseId}-panel-${idx}`;
        const triggerId = `${baseId}-trigger-${idx}`;
        return (
          <div key={item.question} className="accordion-item">
            <button
              id={triggerId}
              type="button"
              className="accordion-trigger"
              aria-expanded={isOpen}
              aria-controls={panelId}
              onClick={() => setOpenIndex(isOpen ? null : idx)}
            >
              <span>{item.question}</span>
              <ChevronDown
                size={18}
                aria-hidden="true"
                style={{
                  flexShrink: 0,
                  transform: isOpen ? "rotate(180deg)" : "rotate(0deg)",
                  transition: "transform 180ms ease",
                }}
              />
            </button>
            {isOpen && (
              <div id={panelId} role="region" aria-labelledby={triggerId} className="accordion-panel">
                {item.answer}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
};
