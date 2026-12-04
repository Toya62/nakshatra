"use client";

import React, { useId } from "react";

interface Props {
  size?: number;
  className?: string;
  style?: React.CSSProperties;
}

/**
 * NakshatraLogo — Kundali Surya-Bindu & Navagraha Orbit Emblem
 * Dual-theme aware vector mark with React.useId()-scoped SVG defs
 * so multiple simultaneous mounts (Navbar + Sidebar) never collide.
 */
export const NakshatraLogo: React.FC<Props> = ({ size = 38, className, style }) => {
  const uid = useId().replace(/:/g, "");
  const bronzeId = `nk-bronze-${uid}`;
  const beadId = `nk-bead-${uid}`;
  const sunMaskId = `nk-sun-${uid}`;
  const orbitMaskId = `nk-orbit-${uid}`;
  const compact = size <= 24;

  return (
    <div
      className={className}
      style={{
        width: `${size}px`,
        height: `${size}px`,
        borderRadius: `${Math.max(6, Math.round(size * 0.24))}px`,
        display: "inline-flex",
        alignItems: "center",
        justifyContent: "center",
        background: "var(--bg-input)",
        border: "1px solid var(--gold-border)",
        boxShadow: "0 2px 10px var(--gold-dim), inset 0 1px 0 rgba(255, 255, 255, 0.12)",
        flexShrink: 0,
        position: "relative",
        overflow: "hidden",
        ...style,
      }}
      aria-hidden="true"
    >
      <svg
        viewBox="0 0 256 256"
        width={size - 4}
        height={size - 4}
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        style={{ display: "block" }}
      >
        <defs>
          <linearGradient id={bronzeId} x1="32" y1="32" x2="224" y2="224" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="var(--gold-primary, #9A5B13)" />
            <stop offset="50%" stopColor="#D4A36A" />
            <stop offset="100%" stopColor="var(--gold-primary, #7D4810)" />
          </linearGradient>
          <radialGradient id={beadId} cx="35%" cy="30%" r="70%">
            <stop offset="0%" stopColor="#F0C98A" />
            <stop offset="55%" stopColor="var(--gold-primary, #A86B24)" />
            <stop offset="100%" stopColor="#6B3D0B" />
          </radialGradient>
          <mask id={sunMaskId}>
            <rect width="256" height="256" fill="white" />
            <ellipse
              cx="128"
              cy="128"
              rx="80"
              ry="33"
              transform="rotate(-34 128 128)"
              stroke="black"
              strokeWidth="10"
              strokeDasharray="190 400"
              strokeDashoffset="-15"
            />
          </mask>
          <mask id={orbitMaskId}>
            <rect width="256" height="256" fill="white" />
            <path d="M 85 88 L 155 88 L 145 125 L 85 125 Z" fill="black" />
          </mask>
        </defs>

        {/* Outer Kundali square + optional inner hairline */}
        <rect
          x="32"
          y="32"
          width="192"
          height="192"
          stroke={`url(#${bronzeId})`}
          strokeWidth={compact ? 5 : 3.4}
        />
        {!compact && (
          <rect x="40" y="40" width="176" height="176" stroke={`url(#${bronzeId})`} strokeWidth="2.2" />
        )}

        {/* Corner Bindu dots */}
        <circle cx="32" cy="32" r="4.8" fill={`url(#${bronzeId})`} />
        <circle cx="224" cy="32" r="4.8" fill={`url(#${bronzeId})`} />
        <circle cx="32" cy="224" r="4.8" fill={`url(#${bronzeId})`} />
        <circle cx="224" cy="224" r="4.8" fill={`url(#${bronzeId})`} />

        {/* Corner diagonal ticks */}
        {!compact && (
          <>
            <line x1="40" y1="40" x2="66" y2="66" stroke={`url(#${bronzeId})`} strokeWidth="2.6" strokeLinecap="round" />
            <line x1="216" y1="40" x2="190" y2="66" stroke={`url(#${bronzeId})`} strokeWidth="2.6" strokeLinecap="round" />
            <line x1="216" y1="216" x2="190" y2="190" stroke={`url(#${bronzeId})`} strokeWidth="2.6" strokeLinecap="round" />
            <line x1="40" y1="216" x2="66" y2="190" stroke={`url(#${bronzeId})`} strokeWidth="2.6" strokeLinecap="round" />
          </>
        )}

        {/* Surya-Bindu (☉) */}
        <g mask={`url(#${sunMaskId})`}>
          <circle cx="128" cy="128" r="32" stroke={`url(#${bronzeId})`} strokeWidth={compact ? 12 : 9.5} />
          {!compact && (
            <circle cx="128" cy="128" r="21" stroke={`url(#${bronzeId})`} strokeWidth="1.8" opacity="0.65" />
          )}
        </g>
        <circle cx="128" cy="128" r={compact ? 9 : 7.5} fill={`url(#${bronzeId})`} />

        {/* Tilted Navagraha orbit + 3 planet beads */}
        <ellipse
          cx="128"
          cy="128"
          rx="80"
          ry="33"
          transform="rotate(-34 128 128)"
          stroke={`url(#${bronzeId})`}
          strokeWidth={compact ? 4.2 : 3.2}
          mask={`url(#${orbitMaskId})`}
        />
        <circle cx="158.7" cy="77.7" r={compact ? 8.5 : 7.5} fill={`url(#${beadId})`} />
        {!compact && <circle cx="196.2" cy="87.5" r="7.5" fill={`url(#${beadId})`} />}
        <circle cx="81.5" cy="180.4" r={compact ? 8.5 : 7.5} fill={`url(#${beadId})`} />
      </svg>
    </div>
  );
};
