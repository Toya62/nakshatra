# Nakshatra Phase 2: Chart Depth & Architecture Deepening Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:subagent-driven-development` (recommended) or `superpowers:executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deepen the chart context the AI receives (D9 Navamsha + key Vargas, full Vimshottari/Yogini Mahadasha tree, Shadbala, per-planet Ashtakavarga, full Yogas, 30-day transit window) while decomposing `synthesize.py` (2,486 lines) and `ConsultationView.tsx` into clean, testable seams.

**Architecture:** Extract `nakshatra/ai/chart_context.py` as the single deep module owning the AI Chart Contract (Section 4 of the Master Plan), split `prompts.py` from `synthesize.py`, add Brihat Jataka & Hora Sara corpus ingestion readiness, and wrap frontend `<Renderer>` in an ErrorBoundary.

**Tech Stack:** Python 3.11 + FastAPI + Swiss Ephemeris, Next.js 16 + React 19 + `@openuidev/react-lang`.

## Global Constraints
- **Five Non-Negotiable Rules:** Engine is truth (LLM never calculates); zero invented dates; every claim cites source/chart fact; Jyotish is guidance (non-fatalistic); Nepali (Devanagari + Romanized) and English are equal citizens.
- Token budget (`PROMPT_TOKEN_BUDGET = 16000`) must never drop the formatted chart summary or retrieved passages; prune raw JSON keys first.
- All existing `tests/test_synthesize.py`, `tests/test_openui.py`, `tests/test_bilingual_ai.py`, and golden eval checks must remain green.

## Review Focus
- **D9 Navamsha Accuracy:** Prompt must show each planet's D9 sign & Vargottama status from `chart["vargas"]["D9"]`, never guessed from D1.
- **Full Dasha Timeline Dates:** Prompt must expose all Mahadasha start/end dates + next 2 AD/PD transitions so `_check_dates` in `validate.py` accepts future timing claims ("your Saturn MD ends on X, then Mercury begins").
- **Shadbala & Ashtakavarga:** Include total Shadbala rupas/virupas per planet and SAV >= 28 / < 25 house strengths + BAV bindus for Lagna/Moon/Sun.
- **Token Budget Safety:** Enriched chart summary must stay compact (< 3,500 tokens) so top-5 corpus passages and system prompt fit comfortably within 16,000 tokens.
- **OpenUI ErrorBoundary:** Malformed LLM OpenUI Lang must never crash `ConsultationView`; ErrorBoundary must fall back cleanly to `ReactMarkdown`.

---

### Task 1: Extract & Deepen `nakshatra/ai/chart_context.py` (The Chart Contract)
- [ ] **Step 1:** Write failing tests in `tests/test_chart_context.py` verifying that `format_chart_contract(chart_dict, intent)` includes: (a) D9 Navamsha placements + Vargottama flags, (b) full Mahadasha sequence with start/end dates, (c) Shadbala totals, (d) SAV + BAV bindus, (e) full Yoga list (not capped at 5), and (f) 30-day transit window.
- [ ] **Step 2:** Create `nakshatra/ai/chart_context.py` moving `_compact_birth_context` and `_format_birth_summary` out of `synthesize.py`, and enrich them with D9, full Dasha tree, Shadbala, Ashtakavarga, and full Yogas.
- [ ] **Step 3:** Re-export `_compact_birth_context` and `_format_birth_summary` in `synthesize.py` for zero breakage; run `pytest tests/test_chart_context.py tests/test_synthesize.py tests/test_validate.py -q`.

### Task 2: Split Prompt Catalog (`nakshatra/ai/prompts.py`) from `synthesize.py`
- [ ] **Step 1:** Move `ConsultationIntent`, `classify_intent`, bilingual `SYSTEM_PROMPT_*` constants, and `get_system_prompt` into `nakshatra/ai/prompts.py`.
- [ ] **Step 2:** Re-export them from `nakshatra/ai/synthesize.py` so existing imports remain intact.
- [ ] **Step 3:** Verify `pytest tests/test_bilingual_ai.py tests/test_openui.py tests/test_synthesize.py -q`, `ruff`, `mypy`.

### Task 3: Add Golden Accuracy Eval Harness (`tests/test_golden_eval.py`)
- [ ] **Step 1:** Create 5+ deterministic golden chart + Q&A fixtures (covering EN, Devanagari NE, Romanized NE, D9 career query, Saturn MD transition timing query, relationship/Kuja Dosha query) with zero live LLM calls.
- [ ] **Step 2:** Assert prompt contract completeness, intent routing accuracy, and `validate_answer()` behavior across all fixtures.

### Task 4: Frontend `<Renderer>` ErrorBoundary & `ConsultationView` Seam Cleanup
- [ ] **Step 1:** Create `web/src/components/OpenUIMessageRenderer.tsx` wrapping `@openuidev/react-lang` `<Renderer />` in a React `ErrorBoundary` that falls back gracefully to `ReactMarkdown` on runtime parse/render errors.
- [ ] **Step 2:** Extract `DomainPredictionsPanel.tsx` from `ConsultationView.tsx` so `ConsultationView.tsx` shrinks from ~1,100 lines to clean chat orchestration.
- [ ] **Step 3:** Run `npx tsc --noEmit`, `npm run lint`, `npm run build`, and `pytest tests/ -q`.
