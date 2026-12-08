"use client";

import React from "react";
import { Crown } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";

interface ProPreviewBannerProps {
  featureName: string;
  previewNote?: string;
}

export const ProPreviewBanner: React.FC<ProPreviewBannerProps> = ({
  featureName,
  previewNote,
}) => {
  const { openPricingModal } = useAuth();
  const { lang } = useLanguage();
  const isNe = lang === "ne";

  return (
    <div
      style={{
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        flexWrap: "wrap",
        gap: "var(--space-3)",
        padding: "var(--space-4) var(--space-5)",
        background: "var(--accent-dim)",
        borderTop: "1px solid var(--accent-border)",
      }}
    >
      <div style={{ display: "flex", flexDirection: "column", gap: "2px", minWidth: 0 }}>
        <div style={{ display: "flex", alignItems: "center", gap: "6px", fontWeight: 700, color: "var(--text-high)", fontSize: "var(--type-small)" }}>
          <Crown size={15} color="var(--accent)" aria-hidden="true" />
          <span>
            {isNe
              ? `${featureName} — नमूना पूर्वावलोकन`
              : `${featureName} — Preview (first 3 rows)`}
          </span>
        </div>
        <p style={{ margin: 0, fontSize: "var(--type-micro)", color: "var(--text-mid)" }}>
          {previewNote ||
            (isNe
              ? "पूरा तालिका, के.पी. सिग्निफिकेटर र चिना PDF खोल्न नक्षत्र प्रो लिनुहोस्।"
              : "Upgrade to Nakshatra Pro to unlock all rows, full KP significators, extended Dashas, and Cheena PDF.")}
        </p>
      </div>
      <button
        type="button"
        onClick={openPricingModal}
        className="btn-primary btn-pill"
        style={{ padding: "8px 16px", fontSize: "var(--type-small)" }}
      >
        {isNe ? "प्रो योजना हेर्नुहोस्" : "Unlock Full Table"}
      </button>
    </div>
  );
};
