# Nakshatra Typography & Font-Scale Standardization Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Eliminate sub-12px hardcoded font sizes and raw font-family strings across `web/src/`, calibrate Devanagari (`Noto Sans Devanagari`) optical sizing alongside `Cinzel` / `Outfit` / `JetBrains Mono`, and enforce a minimum readable floor across desktop, mobile (`402px`), and SVG Kundali charts.

**Architecture:** Anchor all UI typography to the existing `--type-*` and `--font-*` CSS custom properties in `web/src/app/globals.css`, add a dedicated `[lang="ne"]` optical scale rule for Devanagari legibility, replace hardcoded `'Outfit'` / `'JetBrains Mono'` strings in SVG charts with `var(--font-sans)` / `var(--font-mono)`, and enforce a `>= 12px` floor for UI chrome (`>= 9.5px` minimum inside dense SVG 2-column stellium pills).

**Tech Stack:** Next.js 16 (`next/font/google`), CSS Custom Properties (`globals.css`), React 19, TypeScript, SVG, Node `--experimental-strip-types`.

**Spec:** Observed font audit of `web/src/app/layout.tsx`, `web/src/app/globals.css`, `NorthIndianChart.tsx`, `SouthIndianChart.tsx`, `Sidebar.tsx`, and `ActiveNativeBar.tsx`.

## Global Constraints
- **Font-family token discipline**: Never hardcode `'Outfit'`, `'Cinzel'`, or `'JetBrains Mono'` in component styles or SVG attributes; always reference `var(--font-sans)`, `var(--font-serif)`, `var(--font-mono)`, or `var(--font-devanagari)`.
- **Minimum UI readability floor**: No HTML UI text (labels, subtitles, nav items, badges) below `12px` (`0.75rem`); body copy stays `16px` (`1rem`), inputs stay `>= 16px` on mobile to prevent iOS Safari auto-zoom.
- **Devanagari parity**: `[lang="ne"]` text must maintain comfortable line-height (`>= 1.6` for prose, `>= 1.35` for UI labels) so Devanagari matras/ascenders never clip.
- **Numeric alignment**: All planetary degrees, dates, coordinates, and bindu counts must use `var(--font-mono)` with `font-variant-numeric: tabular-nums`.

## Review Focus
- **SVG center badge (`NorthIndianChart.tsx:425`)**: Currently `fontSize="7.5"`; raising to `10` must still fit inside the center diamond badge without clipping.
- **Devanagari matra clipping**: Tight `lineHeight: 1.25` in `Sidebar.tsx` and `0.78rem` buttons in `ActiveNativeBar.tsx` can clip upper/lower vowel signs (`ि`, `ु`, `े`) in Nepali; verify `line-height >= 1.35`.
- **2-column stellium SVG pills**: Raising font sizes in `NorthIndianChart` / `SouthIndianChart` must not overflow `pillW` in 4+ planet houses.
- **Print Cheena PDF (`@media print`)**: Adjusting screen `--type-*` tokens must not break A4/Letter single-page Cheena print density.

---

### Task 1: Calibrate Typography Tokens, Devanagari Optical Scale & Floor in `globals.css`

**Files:**
- Modify: `web/src/app/globals.css:28-38,995-1070`
- Test: `web/tests/typography-audit.test.mjs`

- [ ] **Step 1: Write failing typography audit test `web/tests/typography-audit.test.mjs`**
  Assert:
  - `globals.css` defines `--type-micro: 0.78rem` (or `0.80rem`, `>= 12px`) and `[lang="ne"]` line-height/optical rules.
  - No UI component (`Sidebar.tsx`, `ActiveNativeBar.tsx`, `WorkspaceTabs.tsx`, `BottomNav.tsx`) uses `fontSize` `< 12px` (`0.75rem`).
- [ ] **Step 2: Run `cd web && node tests/typography-audit.test.mjs`** -> Expected: FAIL (`Sidebar.tsx` has `10.5px` / `0.72rem`).
- [ ] **Step 3: Update `web/src/app/globals.css`**
  - Add `[lang="ne"]` body/label line-height (`1.62` body, `1.38` compact UI) and `font-family: var(--font-devanagari), var(--font-sans)` fallback.
  - Ensure `.tabular-nums` enforces `font-family: var(--font-mono); font-variant-numeric: tabular-nums;`.
- [ ] **Step 4: Commit** `style(type): calibrate Devanagari optical line-height and tabular-nums tokens`.

---

### Task 2: Enforce `>= 12px` UI Floor in `Sidebar.tsx`, `ActiveNativeBar.tsx` & `WorkspaceTabs.tsx`

**Files:**
- Modify: `web/src/components/Sidebar.tsx`, `web/src/components/ActiveNativeBar.tsx`, `web/src/app/globals.css`

- [ ] **Step 1: Raise `Sidebar.tsx` sub-12px sizes**
  - `"Workspaces"` section header: `10.5px` -> `12px` (`0.75rem`).
  - Workspace item subtitle: `0.72rem` (`11.5px`) -> `0.78rem` (`12.5px`) with `lineHeight: 1.35`.
  - Workspace item title: `0.88rem` (`14px`) -> `0.92rem` (`14.7px`).
- [ ] **Step 2: Raise `ActiveNativeBar` & `.workspace-tab` readability**
  - `.active-native-bar`: `0.82rem` -> `0.86rem` (`13.8px`).
  - `.native-btn`: `0.78rem` -> `0.8125rem` (`13px`).
  - `.workspace-tab`: `0.85rem` -> `0.875rem` (`14px`).
- [ ] **Step 3: Run `cd web && node tests/typography-audit.test.mjs && npx tsc --noEmit`** -> Expected: PASS.
- [ ] **Step 4: Commit** `style(ui): raise sidebar, ribbon, and tab typography to >=12px readable floor`.

---

### Task 3: Standardize SVG Chart Font Tokens & Minimum Sizes (`NorthIndianChart.tsx`, `SouthIndianChart.tsx`)

**Files:**
- Modify: `web/src/components/NorthIndianChart.tsx`
- Modify: `web/src/components/SouthIndianChart.tsx`

- [ ] **Step 1: Replace raw font strings in `NorthIndianChart.tsx`** (`'Outfit', sans-serif`, `'Cinzel', 'Outfit', serif`, `'JetBrains Mono', monospace`) with `var(--font-sans)`, `var(--font-serif)`, and `var(--font-mono)`.
- [ ] **Step 2: Raise tiny SVG font sizes**
  - `NorthIndianChart.tsx` center varga badge subtitle (`line 425`): `7.5` -> `9.5` (and widen center pill `width` slightly if needed).
  - `NorthIndianChart.tsx` 2-col pill text: `10.5` / `10` (keep crisp inside `66px`/`88px` pills).
  - `SouthIndianChart.tsx` 1-col pill text: `9.5` -> `10.5`, degrees `8` -> `9.5`, sign header `11` -> `12`, house tag `10` -> `11`.
- [ ] **Step 3: Run full frontend verification**:
  `cd web && node tests/typography-audit.test.mjs && node --experimental-strip-types src/lib/chart/layout.test.ts && node --experimental-strip-types src/lib/workspaceRouting.test.ts && npm run test:i18n && npm run test:lib && npx tsc --noEmit && npm run lint`
  Expected: All pass, `0` errors.
- [ ] **Step 4: Commit** `style(chart): unify SVG font-family tokens and raise micro chart font sizes`.
