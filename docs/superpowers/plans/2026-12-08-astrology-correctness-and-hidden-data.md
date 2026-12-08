# Astrology Correctness, Hidden Engine Data & Reliability Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix all verified astrology correctness bugs (D2 Hora nodes, Vimshottari `now` boundary, Kuja Dosha cancellations, Dhana Saham, Double Transit), add timeout/error/retry reliability to every computed view, surface already-computed hidden engine data (Shadbala, KP, Bhava Chalit, Combustion, Sade Sati windows), and clean up misleading/dead UI chrome.

**Architecture:** Fix deterministic invariants in the Python engine first (`core.py`, `dasha_systems.py`, `compatibility.py`, `varshaphal.py`, `transits.py`, `rashi_fal.py`) with regression tests. Then add a shared `AbortSignal.timeout` + `ErrorRetryState` wrapper in Next.js, type and render the already-exported `ChartData` fields (`shadbala`, `kp`, `bhava_chalit`, `combust`, `sade_sati_periods`), and remove dead/duplicate UI surfaces.

**Tech Stack:** Python 3.11, Pydantic v2, Swiss Ephemeris (`pyswisseph` / `mayaastrolib`), pytest, Next.js 16, TypeScript, Lucide icons, `node:test`.

**Spec:** Whole-website user + professional astrologer review (8 Dec 2026) against `main` (`6e800cf`).

## Global Constraints

- Engine truth first: never modify Swiss Ephemeris longitudes or JHora-Lahiri calibration; fix derived formulas and boundary logic only.
- Backwards-compatible JSON: keep existing `ChartData` API fields intact while typing and rendering previously `unknown` sections.
- Every computed frontend view must handle timeout (`>= 20s`) and HTTP errors with a visible `Retry` action (never infinite skeleton).
- Honest AI & astrology output: never show `"Direct Scriptural Synthesis"` when `citations.length === 0 && references.length === 0`; never show internal `"Model: fallback"` debug strings to end users.
- No em-dashes in user-facing UI strings or error messages.

## Review Focus

- D2 Hora node opposition: for any chart, Rahu and Ketu in D2–D60 must never share the same sign (in D2 Cancer/Leo Hora, Rahu and Ketu must occupy opposite Horas: one Cancer, one Leo).
- Dasha boundary instant: at the exact transition date (`2026-12-07` / `2026-12-08`), `current_pd` in the header must match the single row marked `NOW` in the list across Vimshottari, Yogini, and Tribhagi.
- Kuja Dosha consistency: cancellation text must reference only actual planetary signs and Parashari aspects of the chart being evaluated, and severity/cancelled/headline must never contradict.
- Slow/offline backend resilience: if any per-view endpoint times out or returns 500, the view exits its loading skeleton within 20s and shows a working Retry button.
- Dead-code cleanup safety: removing `CalendarSwitcher.tsx` and unused exports must leave `npx tsc --noEmit` and `npm run build` with 0 errors.

---

### Task 1: Fix D2 Hora Node Opposition & Varga Invariant Tests (B1)

**Files:**
- Modify: `nakshatra/core.py:1420-1450` (D2 Hora & varga node forcing)
- Test: `tests/test_varga_invariants.py`

**Interfaces:**
- Consumes: `calculate_chart`, `BirthData` (`nakshatra/core.py`)
- Produces: Opposite-sign Rahu/Ketu invariant across all 16 Vargas (`D1`–`D60`), including Cancer/Leo opposition in `D2`.

- [ ] **Step 1: Write the failing test**

```python
from nakshatra.core import BirthData, calculate_chart

def test_rahu_ketu_opposite_across_all_vargas():
    # Cairo 1984-01-20 07:13 chart where Rahu & Ketu both landed in Leo in D2
    chart = calculate_chart(BirthData(
        year=1984, month=1, day=20, hour=7, minute=13,
        latitude=30.0444, longitude=31.2357, timezone="Africa/Cairo",
    ))
    assert chart.vargas is not None
    for varga, pos in chart.vargas.items():
        rahu = pos.get("North Node") or pos.get("Rahu")
        ketu = pos.get("South Node") or pos.get("Ketu")
        assert rahu and ketu, f"Missing nodes in {varga}"
        assert rahu != ketu, f"Nodes collided in same sign {rahu} in {varga}"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_varga_invariants.py -v`
Expected: FAIL on `D2` where both Rahu and Ketu map to `Leo`.

- [ ] **Step 3: Fix D2 Hora node opposition in `nakshatra/core.py`**

Ensure D2 places Ketu in the opposite Hora (`Cancer` if Rahu is `Leo`, `Leo` if Rahu is `Cancer`) and all other Vargas enforce `opposite_sign(rahu_sign)` for Ketu.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/pytest tests/test_varga_invariants.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add nakshatra/core.py tests/test_varga_invariants.py
git commit -m "fix(core): enforce opposite Rahu/Ketu signs in D2 Hora and all Vargas"
```

---

### Task 2: Unify Dasha "Now" Boundary & Header Consistency (B3)

**Files:**
- Modify: `nakshatra/dasha_systems.py:45-65` (`_find_active` half-open `[start, end)`)
- Modify: `web/src/components/DashaView.tsx` (derive header MD/AD/PD from the same `NOW` item marked in the list)
- Test: `tests/test_dasha_now_boundary.py`

**Interfaces:**
- Consumes: `calculate_yogini_dasha`, `calculate_tribhagi_dasha` (`nakshatra/dasha_systems.py`)
- Produces: Uniform half-open `[start, end)` active period matching across Vimshottari, Yogini, and Tribhagi.

- [ ] **Step 1: Write the failing test**

```python
from nakshatra.dasha_systems import _find_active

def test_dasha_boundary_matches_exactly_one_period():
    periods = [
        {"lord": "Venus", "start": "2026-08-28", "end": "2026-12-07"},
        {"lord": "Sun", "start": "2026-12-07", "end": "2027-02-01"},
    ]
    assert _find_active(periods, "2026-12-07")["lord"] == "Sun"
    assert _find_active(periods, "2026-12-08")["lord"] == "Sun"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_dasha_now_boundary.py -v`
Expected: FAIL (`Venus` returned instead of `Sun` due to inclusive `<=` comparison).

- [ ] **Step 3: Update `_find_active` in `nakshatra/dasha_systems.py` and header derivation in `web/src/components/DashaView.tsx`**

Switch `_find_active` in `dasha_systems.py` to `start <= target < end` (half-open, matching `core.py`), and in `DashaView.tsx` compute the header `MD / AD / PD` from the active list items marked `NOW`.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/pytest tests/test_dasha_now_boundary.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add nakshatra/dasha_systems.py web/src/components/DashaView.tsx tests/test_dasha_now_boundary.py
git commit -m "fix(dasha): unify half-open [start, end) boundary and sync DashaView header"
```

---

### Task 3: Fix Kuja Dosha Cancellations & Gana Dosha Verdict Honesty (B4, C4)

**Files:**
- Modify: `nakshatra/compatibility.py:966-1120`
- Test: `tests/test_compatibility_kuja.py`

**Interfaces:**
- Consumes: `evaluate_chart_kuja_dosha`, `calculate_compatibility` (`nakshatra/compatibility.py`)
- Produces: Fact-checked Kuja cancellation reasons (using actual Mars sign and actual Jupiter Parashari aspects 5th/7th/9th) and aligned `severity` / `cancelled` / `verdict`.

- [ ] **Step 1: Write the failing test**

```python
from nakshatra.core import BirthData, calculate_chart
from nakshatra.compatibility import evaluate_chart_kuja_dosha

def test_kuja_cancellation_uses_real_mars_sign_and_jupiter_aspect():
    # Mars in Libra (house 10 from Capricorn), Jupiter in Sagittarius (aspects Aries/Gemini/Aquarius, NOT Libra)
    chart = calculate_chart(BirthData(
        year=1984, month=1, day=20, hour=7, minute=13,
        latitude=30.0444, longitude=31.2357, timezone="Africa/Cairo",
    ))
    kuja = evaluate_chart_kuja_dosha(chart)
    joined = " ".join(kuja.cancellation_reasons)
    assert "Leo" not in joined
    assert "aspected by benefic Jupiter" not in joined
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_compatibility_kuja.py -v`
Expected: FAIL because false Leo / Jupiter aspect strings are emitted.

- [ ] **Step 3: Fix cancellation checks and Gana Dosha verdict in `nakshatra/compatibility.py`**

Compute Mars sign and Jupiter's actual 5th/7th/9th house aspects from `chart`, align `severity` (`"None"` when cancelled, `"Low"`/`"High"` only when uncancelled), and ensure Gana Dosha (`0/6`) surfaces clearly in the compatibility verdict.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/pytest tests/test_compatibility_kuja.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add nakshatra/compatibility.py tests/test_compatibility_kuja.py
git commit -m "fix(compatibility): derive Kuja cancellations from real signs/aspects and surface Gana Dosha"
```

---

### Task 4: Fix Dhana Saham Formula & Unify Double Transit (F1, F3)

**Files:**
- Modify: `nakshatra/varshaphal.py:160-225` (Dhana Saham distinct from Punya Saham)
- Modify: `nakshatra/rashi_fal.py:271-276` (align Double Transit definition with `transits.py`)
- Test: `tests/test_engine_consistency.py`

**Interfaces:**
- Consumes: `calculate_varshaphal`, `calculate_rashi_fal`, `calculate_transits`
- Produces: Distinct classical Dhana Saham formula (`12th lord - 12th cusp + Lagna` or `Jupiter + 2nd cusp - Moon` per Tajika) and unified Double Transit aspect check.

- [ ] **Step 1: Write the failing test**

```python
from nakshatra.core import BirthData, calculate_chart
from nakshatra.varshaphal import calculate_varshaphal

def test_punya_and_dhana_sahams_are_not_identical_formula():
    chart = calculate_chart(BirthData(
        year=1984, month=1, day=20, hour=7, minute=13,
        latitude=30.0444, longitude=31.2357, timezone="Africa/Cairo",
    ))
    vp = calculate_varshaphal(chart, target_year=2026)
    punya = next(s for s in vp.sahams if s.name == "Punya Saham")
    dhana = next(s for s in vp.sahams if s.name == "Dhana Saham")
    assert punya.longitude != dhana.longitude
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_engine_consistency.py -v`
Expected: FAIL (`punya.longitude == dhana.longitude`).

- [ ] **Step 3: Fix Dhana Saham in `nakshatra/varshaphal.py` and Double Transit in `nakshatra/rashi_fal.py`**

Implement distinct Tajika Dhana Saham formula in `varshaphal.py` and reuse `transits.py` Double Transit aspect logic in `rashi_fal.py`.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/pytest tests/test_engine_consistency.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add nakshatra/varshaphal.py nakshatra/rashi_fal.py tests/test_engine_consistency.py
git commit -m "fix(engine): fix Dhana Saham formula and unify Double Transit logic"
```

---

### Task 5: Timeout, Error State & Retry Across All Computed Views (B2, C5)

**Files:**
- Create: `web/src/components/ErrorRetryState.tsx`
- Modify: `web/src/lib/api.ts` (add `fetchJsonWithTimeout` with `20000ms` `AbortSignal.timeout`)
- Modify: `web/src/components/PanchangaView.tsx`, `YogasView.tsx`, `SpecialLagnasView.tsx`, `VarshaphalView.tsx`, `DoshasView.tsx`, `TransitsView.tsx`, `CompatibilityView.tsx`, `RemediesView.tsx`
- Test: `web/src/lib/apiTimeout.test.ts`

**Interfaces:**
- Consumes: `AbortSignal.timeout`
- Produces: `ErrorRetryState({ message, onRetry })` + `20s` timeout on all computed views (zero infinite skeletons).

- [ ] **Step 1: Write the failing test**

```ts
import test from "node:test";
import assert from "node:assert/strict";
import { formatFetchError } from "./apiErrors.ts";

test("formatFetchError turns TimeoutError into actionable retry message", () => {
  const err = new Error("timed out");
  err.name = "TimeoutError";
  assert.match(formatFetchError(err, "Panchanga"), /timed out.*retry/i);
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd web && node --experimental-strip-types --test src/lib/apiTimeout.test.ts`
Expected: FAIL with module not found

- [ ] **Step 3: Implement `ErrorRetryState.tsx`, `apiErrors.ts`, `20s` timeouts in `api.ts`, and wire error/retry into views**

Ensure every `useEffect` fetch sets `error` on catch/timeout and renders `<ErrorRetryState message={error} onRetry={reload} />` instead of leaving loading skeletons stuck.

- [ ] **Step 4: Run test and Next.js build**

Run: `cd web && node --experimental-strip-types --test src/lib/apiTimeout.test.ts && npx tsc --noEmit && npm run build`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add web/src/components/ErrorRetryState.tsx web/src/lib/apiErrors.ts web/src/lib/apiTimeout.test.ts web/src/lib/api.ts web/src/components/*View.tsx
git commit -m "feat(web): add 20s fetch timeouts and ErrorRetryState across all computed views"
```

---

### Task 6: Surface Hidden Engine Data (Part E: Shadbala, KP, Bhava Chalit, Combustion)

**Files:**
- Modify: `web/src/lib/types.ts` (type `shadbala`, `kp`, `bhava_chalit`, `combust` on `ChartData`)
- Create: `web/src/components/ShadbalaView.tsx`
- Create: `web/src/components/KpView.tsx`
- Modify: `web/src/components/PlanetsTable.tsx` (show Combustion orb badge when `combust` is true)
- Modify: `web/src/components/KundaliWorkspace.tsx` (add `Shadbala` and `KP` sub-tabs)

**Interfaces:**
- Consumes: `chartData.shadbala`, `chartData.kp`, `chartData.bhava_chalit`, `PlanetPosition.combust`
- Produces: Visual Shadbala strength bars (highlighting below-required planets), KP cusps & planet significators table, and Combustion indicator in `PlanetsTable`.

- [ ] **Step 1: Type `ShadbalaReport` and `KpReport` in `web/src/lib/types.ts` and verify `tsc`**
- [ ] **Step 2: Implement `ShadbalaView.tsx`, `KpView.tsx`, and Combustion column/badge in `PlanetsTable.tsx`**
- [ ] **Step 3: Wire `Shadbala` and `KP` sub-tabs into `KundaliWorkspace.tsx`**
- [ ] **Step 4: Run `npx tsc --noEmit && npm run build`**
- [ ] **Step 5: Commit**

```bash
git add web/src/lib/types.ts web/src/components/ShadbalaView.tsx web/src/components/KpView.tsx web/src/components/PlanetsTable.tsx web/src/components/KundaliWorkspace.tsx
git commit -m "feat(web): surface Shadbala bars, KP cusps/significators, and combustion state"
```

---

### Task 7: Clean Varga Headings, Honest AI Grounding, Labels & Dead Code (B5, C1–C3, C7, Part H)

**Files:**
- Modify: `web/src/components/KundaliWorkspace.tsx` (sync left/right chart title with selected Varga, e.g. `Divisional Chart (D2)`)
- Modify: `web/src/components/ConsultationView.tsx` (hide `"Model: fallback"` internal string from end users; in `Why` inspector, state `"No retrieved verses for this query"` honestly without claiming BPHS grounding when `references.length === 0`)
- Modify: `web/src/components/MuhurthaView.tsx` (`"Event Date"` / `"Event Time"` instead of `"Date of Birth"`)
- Modify: `web/src/components/CompatibilityView.tsx` (label pre-filled partner `"Example Partner (Replace with actual details)"`)
- Delete: `web/src/components/CalendarSwitcher.tsx` (unused dead file)

- [ ] **Step 1: Update headings, Muhurtha/Milan labels, and honest Consultation `Why` modal**
- [ ] **Step 2: Remove dead `CalendarSwitcher.tsx`**
- [ ] **Step 3: Run `cd web && npx tsc --noEmit && npm run build`**
- [ ] **Step 4: Commit**

```bash
git add -A web/src/
git commit -m "fix(web): align Varga titles, fix Muhurtha/Milan labels, honest AI modal, remove dead code"
```

---

## Final Verification

- [ ] Backend: `.venv/bin/ruff check nakshatra tests && .venv/bin/mypy nakshatra && .venv/bin/pytest tests/test_varga_invariants.py tests/test_dasha_now_boundary.py tests/test_compatibility_kuja.py tests/test_engine_consistency.py -q`
- [ ] Frontend: `cd web && node --experimental-strip-types --test src/lib/apiTimeout.test.ts src/lib/varga.test.ts src/lib/lagnaBoundary.test.ts && npx tsc --noEmit && npm run build`
