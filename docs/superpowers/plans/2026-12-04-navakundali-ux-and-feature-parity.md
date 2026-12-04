# Nava Kundali Feature Parity & Crafted UI/UX Overhaul Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:subagent-driven-development` (recommended) or `superpowers:executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Bring full Nava Kundali (Mero Jyotish) astrological feature parity (Yogini Dasha, Tribhagi Dasha, standalone Mangalik/Sade Sati analysis, Sapana Fal, Printable Cheena/Janma Patrika) while replacing generic AI-dashboard card soup with a calm, authentic, native-feeling bilingual (EN/NE) UX.

**Architecture:** Deepen the Python astronomical engine (`nakshatra/dasha_systems.py`, `nakshatra/doshas.py`, `nakshatra/sapana_fal.py`) behind clean FastAPI endpoints, and restructure the Next.js frontend around seeker-intent navigation (Today & Patro, My Kundali/Cheena, Match & Guidance, AI Consultation), editorial hairline layouts, mobile bottom-bar ergonomics, and print-ready Cheena Patrika export.

**Tech Stack:** Python 3.11 + FastAPI + Swiss Ephemeris (`pyswisseph`), Next.js 16 + React 19 + TypeScript, `@openuidev/react-lang` + Zod 4, CSS design tokens (`globals.css`), `lucide-react`.

## Global Constraints
- 100% bilingual parity (`en.ts` and `ne.ts`) with Devanagari numerals (`०-९`) in Nepali mode and Western numerals in English mode.
- Zero emojis in UI code or markup; use Lucide icons or `VedicIcons.tsx` geometric primitives.
- All astronomical math stays deterministic in Python (`pyswisseph` / `core.py`); frontend never computes ephemeris math.
- Mobile-first stability at `402px` width (`0px` horizontal overflow, `min-h-[100dvh]`, `tabular-nums` on all degrees/times/dates).
- `ruff`, `mypy`, `pytest`, `npm run test:i18n`, `npx tsc --noEmit`, `npm run lint`, and `npm run build` must pass after each milestone.

## Review Focus
- **Yogini Dasha seed & balance:** Must derive from Moon's exact Nakshatra `(nak_idx + 3) % 8` with proportional remaining first-dasha balance matching classical Nepali Panchanga convention.
- **Tribhagi Dasha modes:** Must support both standard 80-year (`2/3` of Vimshottari) and unbalanced/classical variants without mutating shared Vimshottari state.
- **Cheena Print Layout:** Printing (`window.print()` / PDF) must hide sidebar/navbar/toggles and render crisp North Indian D1 + D9 SVG charts, BS/AD birth header, Graha table, and Dasha summary in both EN and NE without clipping Devanagari matras.
- **Navigation Reorganization:** Reorganizing 14 flat sidebar items into 4 intuitive groups + mobile bottom bar must preserve existing deep-link tab IDs and zero-reload switching.
- **Mangalik Cancellation:** Must evaluate classical Parashari exceptions (e.g., Mars in Aries/Scorpio/Capricorn, Jupiter conjunction/aspect, Moon/Venus strength) instead of a naive 1/4/7/8/12 boolean.

---

### Task 1: Backend Yogini & Tribhagi Dasha Engine (`nakshatra/dasha_systems.py`)
- [ ] **Step 1:** Write failing unit tests in `tests/test_dasha_systems.py` covering Yogini 36-year cycle (Mangala 1, Pingala 2, Dhanya 3, Bhramari 4, Bhadrika 5, Ulka 6, Siddha 7, Sankata 8), Antardasha sub-periods, and Tribhagi 80-year balanced + unbalanced calculations.
- [ ] **Step 2:** Implement `calculate_yogini_dasha(moon_lon, birth_dt)` and `calculate_tribhagi_dasha(moon_lon, birth_dt, mode="balanced")` in `nakshatra/dasha_systems.py`.
- [ ] **Step 3:** Expose `POST /dashas/extended` (returning Vimshottari, Yogini, and Tribhagi in one response) in `nakshatra/api.py`.
- [ ] **Step 4:** Verify `pytest tests/test_dasha_systems.py`, `ruff`, `mypy`.

### Task 2: Dedicated Dosha Analyzer (`nakshatra/doshas.py`)
- [ ] **Step 1:** Write tests in `tests/test_doshas.py` for Mangalik Dosha (Lagna, Moon, Venus charts + cancellation rules), Sade Sati (12th, 1st, 2nd from Moon + Dhaiya 4th/8th), and Kalsarpa summary.
- [ ] **Step 2:** Implement `analyze_mangalik_dosha(chart)` and `analyze_sadesati_status(chart, transit_saturn_sign)` in `nakshatra/doshas.py` (reusing existing `compatibility.py` / `transits.py` primitives without duplication).
- [ ] **Step 3:** Expose `POST /doshas` in `nakshatra/api.py`.
- [ ] **Step 4:** Verify `pytest tests/test_doshas.py`, `ruff`, `mypy`.

### Task 3: Bilingual Sapana Fal (Dream Interpretation) Module
- [ ] **Step 1:** Create `nakshatra/sapana_fal.py` with curated classical Vedic/Nepali dream symbols (categorized: auspicious, cautionary, spiritual, nature, deities, daily life) with bilingual EN/NE interpretations and traditional classical grounding.
- [ ] **Step 2:** Expose `GET /sapana-fal?q=...` in `nakshatra/api.py` and write `tests/test_sapana_fal.py`.
- [ ] **Step 3:** Verify `pytest tests/test_sapana_fal.py`, `ruff`, `mypy`.

### Task 4: Frontend Navigation & UX Architecture Overhaul (Anti-AI-Dashboard Pass)
- [ ] **Step 1:** Reorganize `Sidebar.tsx` into 4 clear seeker-focused groups (**Today & Patro**, **My Kundali / Cheena**, **Dashas & Doshas**, **Match & Guidance**) instead of a flat 14-item list.
- [ ] **Step 2:** Add a sleek **Mobile Bottom Navigation Bar** (`Today`, `Kundali`, `Dasha`, `Consult`, `More`) at `<= 768px` in `page.tsx` / `BottomNav.tsx` so mobile users get native app ergonomics instead of opening a drawer for every switch.
- [ ] **Step 3:** Add a compact **Today's Patro & Panchanga Hero Ribbon** on the landing/Today view using hairline dividers and calm typographic hierarchy (replacing generic multi-card SaaS boxes).
- [ ] **Step 4:** Refine `globals.css` surface contrast, hairline table dividers, spacing rhythm, and warm parchment light-mode polish.

### Task 5: Extended Dashas, Dosha Center & Sapana Fal Views
- [ ] **Step 1:** Upgrade `DashaView.tsx` with a segmented switcher: **Vimshottari (120y)** | **Yogini (36y)** | **Tribhagi (80y)** using clean hairline timeline rows.
- [ ] **Step 2:** Add `DoshasView.tsx` unifying **Mangalik Dosha** (with cancellation factors), **Sade Sati / Dhaiya** (current Saturn transit status), and **Kalsarpa** in one focused view.
- [ ] **Step 3:** Add `SapanaFalView.tsx` with instant bilingual search, category filter chips, and classical interpretation rows.
- [ ] **Step 4:** Add all new i18n keys to `types.ts`, `en.ts`, and `ne.ts`; verify `npm run test:i18n`.

### Task 6: Printable Cheena / Janma Patrika Export
- [ ] **Step 1:** Create `CheenaPrintView.tsx` + `@media print` stylesheet in `globals.css` rendering an authentic traditional Nepali/Vedic birth patrika (Header with BS/AD date & place, North Indian Lagna + Navamsha D9 charts, Graha degree table, Panchanga summary, active Vimshottari & Yogini Dashas, key Yogas).
- [ ] **Step 2:** Add **Print / Save Cheena PDF** action button inside `KundaliView.tsx` (works cleanly in both EN and NE).

### Task 7: Final Full-Stack Verification
- [ ] **Step 1:** Run `pytest tests/ -q`, `ruff`, `mypy`, `npm run test:i18n`, `npm run test:lib`, `npx tsc --noEmit`, `npm run lint`, `npm run build`.
- [ ] **Step 2:** Verify live localhost in both EN and NE (desktop + 402px mobile + print preview).
