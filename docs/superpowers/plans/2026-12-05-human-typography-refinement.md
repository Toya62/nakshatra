# Human Typography & Functional Heading Refinement Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the AI-overused `Outfit` sans-serif with `IBM Plex Sans` across the web app and restrict `Cinzel` + `gold-gradient-text` strictly to the `NAKSHATRA` brand wordmark and Kundali numerals.

**Architecture:** Update `next/font/google` in `web/src/app/layout.tsx` (`IBM_Plex_Sans` weights `400, 500, 600, 700`), map `--font-sans` in `web/src/app/globals.css`, replace `gold-gradient-text` + `title-serif` on functional workspace headings with clean `--text-high` sans typography, and enforce both rules in `web/tests/typography-audit.test.mjs`.

**Tech Stack:** Next.js 16 (`next/font/google`), CSS Custom Properties, React 19, TypeScript.

## Global Constraints
- **Zero `Outfit` references**: `layout.tsx`, `globals.css`, and `README.md` must reference `IBM Plex Sans` (`--font-ibm-plex-sans`).
- **Wordmark-only `gold-gradient-text`**: Only `Navbar.tsx` and `Sidebar.tsx` `NAKSHATRA` brand wordmarks may use `gold-gradient-text`.
- **Full verification**: `typography-audit.test.mjs`, `test:i18n`, `test:lib`, `npx tsc --noEmit`, `npm run lint`, and `npm run build` must pass.

---

### Task 1: Add Failing Font & Heading Assertions to `web/tests/typography-audit.test.mjs`
- [ ] **Step 1**: Assert `layout.tsx` imports `IBM_Plex_Sans` (not `Outfit`), `globals.css` uses `--font-ibm-plex-sans`, and `CompatibilityView.tsx` / `TimelineView.tsx` / `MuhurthaView.tsx` / `page.tsx` do not use `gold-gradient-text`.
- [ ] **Step 2**: Run `cd web && node tests/typography-audit.test.mjs` -> Expected: FAIL.

### Task 2: Swap `Outfit` → `IBM Plex Sans` (`layout.tsx`, `globals.css`, `README.md`)
- [ ] **Step 1**: Replace `Outfit` with `IBM_Plex_Sans` (`variable: "--font-ibm-plex-sans"`) in `web/src/app/layout.tsx`.
- [ ] **Step 2**: Update `--font-sans` in `web/src/app/globals.css` and update `README.md`.

### Task 3: Clean Functional Headings (`CompatibilityView.tsx`, `TimelineView.tsx`, `MuhurthaView.tsx`, `page.tsx`)
- [ ] **Step 1**: Remove `gold-gradient-text` and `title-serif` from functional workspace/modal headings, rendering crisp `var(--text-high)` headings with `var(--font-sans)`.
- [ ] **Step 2**: Run full verification (`typography-audit.test.mjs`, `test:i18n`, `test:lib`, `tsc --noEmit`, `lint`, `build`) and commit.
