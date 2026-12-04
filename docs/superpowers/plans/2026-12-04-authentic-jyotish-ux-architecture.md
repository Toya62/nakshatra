# Authentic Jyotish UX & Information Architecture Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:subagent-driven-development` (recommended) or `superpowers:executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Redesign Nakshatra from a 16-tab "AI-generated SaaS dashboard" into a calm, authentic, practitioner-grade Vedic Astrology (Jyotish) workspace modeled on real Parashari / Nepali Patrika workflow and Nava Kundali clarity.

**Architecture:** Consolidate 16 fragmented views into 5 cohesive practitioner workspaces (**Today & Patro**, **Kundali & Cheena**, **Dasha & Gochar**, **Match & Doshas**, **Consult & Upaya**) backed by a persistent 1-line Active Native Ribbon, side-by-side D1 + D9 + Chandra charts, and clean editorial typography instead of nested card boxes.

**Tech Stack:** Next.js 16 + React 19 + TypeScript, CSS Design Tokens (`globals.css` — warm paper Light Mode + deep Observatory Dark Mode), `@openuidev/react-lang` (with devtools upsell disabled), Python FastAPI + Swiss Ephemeris.

## Global Constraints
- **How Vedic Astrology Actually Works (4-Layer Jyotish Workflow):**
  1. *Kala (Today's Sky)*: BS Date, Panchanga 5 limbs, Rahu Kalam, Hora/Choghadiya, Daily Rashi Fal.
  2. *Sthana & Bala (Natal Promise)*: Lagna (D1) + Navamsha (D9) + Moon chart side-by-side, Graha degrees/dignity/Nakshatra-Pada, Ashtakavarga bindu strength, Yogas & Special Lagnas.
  3. *Dasha × Gochar (Timing Synthesis)*: Vimshottari + Yogini + Tribhagi overlaid with live Saturn/Jupiter/Rahu-Ketu transits and Sade Sati/Dhaiya.
  4. *Milan, Dosha & Upaya (Guidance)*: Ashtakoota + Mangalik (with cancellations), Remedies, Sapana Fal, Scriptural AI Consultation, Printable Cheena PDF.
- **Anti-AI-UI Discipline:**
  - Maximum 5 top-level workspaces (sub-views live as clean underline tabs inside each workspace).
  - Zero SaaS card soup: use 1px hairline borders, whitespace, and clear typographic hierarchy (`Cinzel` display only on titles, `Outfit` / `Noto Sans Devanagari` body, `JetBrains Mono` `tabular-nums` on degrees & dates).
  - Warm Sacred Paper Light Mode (`#faf6ee` parchment, `#78350f` vermilion-brass accents) as a first-class Nepali Patro experience alongside Dark Mode.
  - Zero third-party devtools/upsell popups in UI (`[data-openui-devtools-auto-mount]` hidden).
- Bilingual EN/NE + Devanagari numerals (`०-९`) + 402px mobile stability preserved 100%.

## Review Focus
- **Deep-link compatibility:** Existing URL hashes (`#kalsarp`, `#muhurtha`, `#varshaphal`, `#special-lagnas`, `#chakra`, `#rashi-fal`, `#sapana-fal`, `#doshas`) must still route directly into the right workspace + inner sub-tab without breaking bookmarks.
- **Zero duplicate chart calculations:** Switching sub-tabs inside **Kundali & Cheena** or **Dasha & Gochar** must reuse cached `ChartData` and avoid redundant `/chart` API calls.
- **Side-by-side D1 + D9 responsiveness:** Desktop shows D1 + D9 side-by-side; mobile (`<= 768px`) stacks or toggles cleanly with `0px` horizontal overflow.
- **Active Native Ribbon:** Always visible below Navbar on desktop/mobile when a chart is loaded, showing BS/AD date, Lagna, Moon Rashi, Nakshatra, and Current Mahadasha in 1 compact bar (plus instant "Edit Birth" button).
- **Light Mode Contrast:** All Vedic status badges (exalted emerald, debilitated rose, brass gold) must pass >= 4.5:1 contrast on `#faf6ee` warm parchment.

---

### Task 1: Persistent Active Native Ribbon & 5-Workspace Shell
- [ ] **Step 1:** Create `web/src/components/ActiveNativeBar.tsx` — slim 1-line summary strip showing Native Place, Birth Date (AD/BS), Lagna, Moon Sign + Nakshatra, Active Dasha, and a quick `Edit Birth` / `Cheena PDF` trigger.
- [ ] **Step 2:** Collapse `Sidebar.tsx` and `BottomNav.tsx` into 5 clean workspaces:
  1. `today` (**Today & Patro**: Patro Calendar, Daily Panchanga, Muhurta, Daily Rashi Fal)
  2. `kundali` (**Kundali & Cheena**: D1+D9 Charts, Graha Table, Ashtakavarga, Yogas, Special Lagnas, Chakras, Varshaphal)
  3. `timing` (**Dasha & Gochar**: Vimshottari/Yogini/Tribhagi Dashas, Timeline, Live Transits, Sade Sati)
  4. `milan` (**Match & Doshas**: Kundali Milan, Mangalik + Sade Sati + Kalsarpa Dosha Center)
  5. `consult` (**Consult & Upaya**: AI Jyotish Consultation, Remedies & Upayas, Sapana Fal)
- [ ] **Step 3:** Preserve legacy hash routing (`#panchanga`, `#kalsarp`, etc.) by mapping them cleanly to `(workspace, subTab)`.

### Task 2: Authentic "Kundali & Cheena" Workspace (`KundaliWorkspace.tsx`)
- [ ] **Step 1:** Replace single-chart-plus-right-rail with authentic **D1 (Lagna) + D9 (Navamsha)** dual-chart toggle/side-by-side view (with 1-click switch to any D2–D60 Varga or South Indian grid).
- [ ] **Step 2:** Organize secondary depth (**Graha Table**, **Ashtakavarga**, **Yogas**, **Special Lagnas**, **Chakras**, **Varshaphal**) into clean horizontal underline sub-tabs — never 8 stacked cards on one page.
- [ ] **Step 3:** Surface **Cheena PDF** and **Edit Birth Details** cleanly in the workspace header.

### Task 3: Unified "Today & Patro" + "Dasha & Gochar" Workspaces
- [ ] **Step 1:** Build `TodayWorkspace.tsx` featuring a **Daily Panchanga Hero Strip** (BS Date, Tithi, Vara, Nakshatra, Yoga, Karana, Sunrise/Sunset, Rahu Kalam) above clean sub-tabs for **Nepali Patro**, **Muhurta**, and **Rashi Fal**.
- [ ] **Step 2:** Build `TimingWorkspace.tsx` pairing **Dasha Systems** (Vimshottari / Yogini / Tribhagi) with **Live Gochar Transits** so practitioners can read Dasha + Transit together.

### Task 4: Warm Sacred Parchment Light Mode & Editorial Typography
- [ ] **Step 1:** Tune `[data-theme="light"]` tokens in `globals.css` from cold SaaS grey to warm Nepali Patrika parchment (`--bg-void: #f5efe2`, `--bg-base: #faf6ee`, `--bg-card: #fffdf8`, `--gold-primary: #9a5b13`, `--border-card: rgba(120, 53, 15, 0.14)`).
- [ ] **Step 2:** Replace rounded box borders on data lists with crisp 1px hairline dividers (`border-bottom: 1px solid var(--border-subtle)`) and `tabular-nums` alignment across tables.

### Task 5: Verification & Mobile Check
- [ ] **Step 1:** Run `npm run test:i18n`, `npm run test:lib`, `npx tsc --noEmit`, `npm run lint`, `npm run build`, and `pytest tests/ -q`.
- [ ] **Step 2:** Verify all 5 workspaces + legacy deep links on desktop + 402px mobile in EN and NE.
