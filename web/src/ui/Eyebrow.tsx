"use client";

import React from "react";

interface EyebrowProps {
  children: React.ReactNode;
  className?: string;
}

export const Eyebrow: React.FC<EyebrowProps> = ({ children, className = "" }) => (
  <span className={`eyebrow ${className}`.trim()}>
    <span className="eyebrow-diamond" aria-hidden="true">◆</span>
    <span>{children}</span>
  </span>
);
