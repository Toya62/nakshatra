# Nakshatra Ecosystem Adaptation & Production Architecture Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Elevate `nakshatra` to production-grade Jyotish accuracy, clean deep-module backend architecture, and Emil Kowalski-caliber frontend interaction craft by adapting proven patterns, datasets, and test vectors from the open-source Vedic astrology and Nepali Patro ecosystem.

**Architecture:** Consolidate `nakshatra`'s existing calculation modules behind a deep `JyotishEngine` facade shared by FastAPI (`api.py`) and MCP (`mcp_server.py`), decompose the 78 KB `nakshatra/ai/synthesize.py` into a clean `ConsultationPipeline` seam, ground Nepali BS/Tithi logic with offline verified calendar tables and Patro event rules, and apply targeted CSS transition/accessibility craft (`emil-design-eng`) across `web/src/`.

**Tech Stack:** Python 3.11+, FastAPI, `pyswisseph`, `pydantic`, MCP SDK, Next.js 16, React 19, TypeScript, Tailwind CSS / CSS design tokens.

**Spec:** Synthesis of `/writing-plans`, `/improve-codebase-architecture` (`codebase-design` deep-module vocabulary), and `/emil-design-eng` applied to `nakshatra` + 8 reference GitHub repositories (`Dhruvil-8/VedicJyotish`, `RoxyAPI/jyotish-vedic-astrology-app`, `VedAstro/VedAstro`, `srinidhi-git/astro-app`, `diliprk/VedicAstro`, `sandesPathak/nepali-tithi`, `opennp/nepali-dates` + `sonill/nepali-dates`, `shivathapaa/nepali_calendar_utils`).

## Global Constraints
- **License hygiene**: Never copy GPL/AGPL source code verbatim. Adapt mathematical specifications, JSON calendar tables, prompt contracts, UI patterns, and independent test vectors cleanly into `nakshatra`.
- **Deep-module discipline (`codebase-design`)**: Every new module exposes a minimal **interface** hiding rich **implementation** behind a testable **seam**; eliminate duplicate orchestration between `api.py` and `mcp_server.py`.
- **Zero LLM math**: All astronomical degrees, dashas, tithis, and yogas must remain 100% deterministic in Python (`pyswisseph`); LLMs only interpret `ChartPromptContract` JSON.
- **Emil Design Engineering**: Zero `transition: all`; target `transform` and `opacity` with `cubic-bezier(0.16, 1, 0.3, 1)`; physical `:active` `scale(0.97)`; `prefers-reduced-motion` support; `:focus-visible` `outline-offset: 2px`.
- **Existing test parity**: `pytest tests/ -q`, `npm run test:i18n`, `npm run test:lib`, `npx tsc --noEmit`, `npm run lint`, and `npm run build` must all pass after every phase.

## Review Focus
- **FastAPI vs MCP drift**: If `api.py` and `mcp_server.py` call calculation helpers with different default ayanamsa/house flags, AI agents and web UI disagree; pin both to `JyotishEngine` with one shared default config.
- **BS 2000–2100 boundary & leap-month (Adhik Masa) dates**: `nepali_datetime` and static JSON tables can diverge on historical/future BS boundaries; pin with cross-check tests against `bs_calendar_data.py`.
- **Large AI synthesis failures & empty citations**: Splitting `synthesize.py` must preserve `validate.py` chart-grounding checks and graceful fallback when OpenUI or RAG returns empty chunks.
- **Reduced motion & keyboard focus**: Adding spring transitions must never trap keyboard focus or animate when `prefers-reduced-motion: reduce` is active.
- **402px mobile stability**: Adapted Ashtakoota / Antardasha / Patro event layouts must maintain `0px` horizontal overflow.

---

## Phase 1: Deep Calculation Facade & Reference Cross-Verification
*Adapted from: `VedAstro/VedAstro`, `VedAstro/vedastro-api-examples`, `srinidhi-git/astro-app`, `diliprk/VedicAstro`*

### Task 1.1: Introduce Deep `JyotishEngine` Seam (`nakshatra/engine.py`)
**Files:**
- Create: `nakshatra/engine.py`
- Modify: `nakshatra/api.py`, `nakshatra/mcp_server.py`
- Test: `tests/test_engine.py`

**Interfaces:**
- Produces: `JyotishEngine(default_ayanamsa=Ayanamsa.LAHIRI, default_house_system=HouseSystem.WHOLE_SIGN)` with methods `natal_chart(birth: BirthData, vargas=...)`, `panchanga(dt, lat, lon, tz)`, `compatibility(a: BirthData, b: BirthData)`, `transits(birth: BirthData, target_dt)`, `muhurtha(dt, lat, lon, tz)`.
- Consumes: `core.py`, `panchanga.py`, `compatibility.py`, `transits.py`, `muhurtha.py`, `yogas.py`.

- [ ] **Step 1: Write failing parity test in `tests/test_engine.py`**
  Assert `JyotishEngine().natal_chart(sample_birth)` matches `calculate_chart(sample_birth)` and `mcp_server.py` + `api.py` resolve identical defaults.
- [ ] **Step 2: Run `pytest tests/test_engine.py -q`** -> Expected: FAIL (`ModuleNotFoundError: nakshatra.engine`).
- [ ] **Step 3: Implement `nakshatra/engine.py`** wrapping core calculation modules behind 5 cohesive methods, then wire `api.py` and `mcp_server.py` to consume a shared `engine` instance.
- [ ] **Step 4: Run `pytest tests/test_engine.py tests/ -q`** -> Expected: PASS.
- [ ] **Step 5: Commit** `refactor(engine): unify FastAPI and MCP behind deep JyotishEngine seam`.

### Task 1.2: Shodashavarga, Yoga & KP Sub-Lord Cross-Verification
*Adapted from: `srinidhi-git/astro-app` (D1–D60 & Graha Drishti), `VedAstro` (Yoga rules), `diliprk/VedicAstro` (KP sub-lords)*

**Files:**
- Create: `nakshatra/kp.py` (optional Krishnamurthi Paddhati 249-sub-lord lookup adapter)
- Create: `tests/test_vedastro_cross_check.py`

- [ ] **Step 1: Write golden cross-check tests** for classical Lahiri reference charts (known Lagna, Moon Nakshatra-Pada, D9 Navamsha placement, and Gaja Kesari / Budhaditya / Pancha Mahapurusha yogas).
- [ ] **Step 2: Implement `nakshatra/kp.py`** (`get_kp_sign_star_sub(sidereal_deg: float) -> KPDesignation`) using Vimshottari proportional arc math (`13°20'` nakshatra split by dasha years / 120).
- [ ] **Step 3: Run `pytest tests/test_vedastro_cross_check.py -q`** -> Expected: PASS.
- [ ] **Step 4: Commit** `feat(jyotish): add KP sub-lord module and reference chart cross-checks`.

---

## Phase 2: Nepali Patro, Offline BS Data & Tithi Event Engine
*Adapted from: `opennp/nepali-dates`, `sonill/nepali-dates`, `sandesPathak/nepali-tithi`, `shivathapaa/nepali_calendar_utils`*

### Task 2.1: Offline BS `2000–2100` Verification Table & Patro Events
**Files:**
- Create: `nakshatra/data/bs_calendar_data.py`
- Create: `nakshatra/patro_events.py`
- Modify: `nakshatra/calendar_bs.py`
- Test: `tests/test_patro_events.py`

**Interfaces:**
- Produces: `get_patro_events(tithi_num: int, paksha: str, bs_month: int, bs_day: int) -> list[PatroEvent]` (Ekadashi, Purnima, Aunsi, Chaturthi, Sankranti, Adhik Masa flag) + `verify_bs_month_days(bs_year: int) -> tuple[int, ...]`.

- [ ] **Step 1: Write failing tests in `tests/test_patro_events.py`** covering known Nepali Patro dates (e.g. Baisakh 1 Sankranti, Shukla Ekadashi, Krishna Amavasya/Aunsi) and BS `2000–2100` month-length integrity (each year sums to `365` or `366`).
- [ ] **Step 2: Run `pytest tests/test_patro_events.py -q`** -> Expected: FAIL.
- [ ] **Step 3: Add `nakshatra/data/bs_calendar_data.py` and `nakshatra/patro_events.py`**; expose via `calendar_bs.py` and `/panchanga` response.
- [ ] **Step 4: Run `pytest tests/test_patro_events.py tests/ -q`** -> Expected: PASS.
- [ ] **Step 5: Commit** `feat(patro): add offline BS validation table and Surya-Siddhanta Tithi events`.

---

## Phase 3: AI Consultation Pipeline Deepening & Antardasha-Transit Synthesis
*Adapted from: `Dhruvil-8/VedicJyotish` (Gemini structured chart-to-reading patterns), `VedAstro/vedastro-api-examples` (MCP tool ergonomics)*

### Task 3.1: Decompose `nakshatra/ai/synthesize.py` Behind `ConsultationPipeline`
**Files:**
- Create: `nakshatra/ai/pipeline.py`
- Modify: `nakshatra/ai/synthesize.py`, `nakshatra/ai/service.py`
- Test: `tests/test_ai_pipeline.py`

**Interfaces:**
- Produces: `ConsultationPipeline.run(request: ConsultRequest, provider: LLMProvider) -> ConsultResponse` with explicit internal stages (`context -> retrieval -> synthesis -> validation`).

- [ ] **Step 1: Write unit tests in `tests/test_ai_pipeline.py`** using a deterministic fake `LLMProvider` adapter to verify `ChartPromptContract` includes active Mahadasha + Antardasha + Gochar transit house-from-Moon, and `validate.py` catches degree hallucinations.
- [ ] **Step 2: Extract `ConsultationPipeline` into `nakshatra/ai/pipeline.py`** so `synthesize.py` shrinks into focused stage helpers and `service.py` calls one clean seam.
- [ ] **Step 3: Run `pytest tests/test_ai_pipeline.py tests/ -q`** -> Expected: PASS.
- [ ] **Step 4: Commit** `refactor(ai): extract deep ConsultationPipeline seam from synthesize.py`.

---

## Phase 4: Production UI & Emil Kowalski Design Engineering
*Adapted from: `RoxyAPI/jyotish-vedic-astrology-app`, `Dhruvil-8/VedicJyotish`, `/emil-design-eng`*

### Task 4.1: Transition, Tactile Feedback & A11y Audit (`web/src/`)
**Files:**
- Modify: `web/src/app/globals.css`
- Modify: `web/src/components/Navbar.tsx`, `web/src/components/CalendarSwitcher.tsx`, `web/src/components/ThemeToggle.tsx`, `web/src/components/LanguageToggle.tsx`
- Test: `npm run test:i18n && npm run test:lib && npx tsc --noEmit && npm run lint && npm run build`

- [ ] **Step 1: Audit `web/src/` for `transition: all` and missing `:active` / `:focus-visible` states** using `grep -rn "transition: all\|transition-all" web/src/`.
- [ ] **Step 2: Replace `transition: all` / `transition-all`** with targeted `transition: transform 180ms cubic-bezier(0.16, 1, 0.3, 1), opacity 150ms ease, border-color 150ms ease, background-color 150ms ease`.
- [ ] **Step 3: Add tactile `:active` press (`scale(0.97)`)**, trigger-aligned `transform-origin` on dropdowns/popovers, `:focus-visible` (`outline: 2px solid var(--gold-primary); outline-offset: 2px`), and `@media (prefers-reduced-motion: reduce)` reset in `globals.css`.
- [ ] **Step 4: Verify frontend suite**:
  Run: `cd web && npm run test:i18n && npm run test:lib && npx tsc --noEmit && npm run lint && npm run build`
  Expected: PASS (`0` errors).
- [ ] **Step 5: Commit** `polish(ui): apply Emil design-engineering transitions, tactile press, and a11y focus rings`.
