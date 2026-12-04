# Kundali Chart Readability, Theme Parity & Dual-Varga Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Eliminate corner-triangle pill clipping and tight retro/dignity spacing in `NorthIndianChart.tsx`, bring `SouthIndianChart.tsx` to full Light/Dark theme parity without silent stellium truncation, and make both side-by-side charts in `KundaliWorkspace.tsx` independently switchable across `D1–D60`.

**Architecture:** Extract pure SVG layout geometry helpers (`getChamberPillLayout`) into a unit-tested `web/src/lib/chart/` module so corner-triangle vs diamond-chamber pill bounds and South Indian stellium 2-column wrapping are verified by Node tests before rendering. Replace hardcoded dark hex colors in `SouthIndianChart.tsx` with existing CSS design tokens (`--chart-bg`, `--chart-pill-bg`, `--gold-vivid`, `--text-high`) and wire `rightVarga` state in `KundaliWorkspace.tsx`.

**Tech Stack:** React 19, TypeScript, SVG, CSS Custom Properties (`globals.css`), Node `--experimental-strip-types` (`node:test`).

**Spec:** Live Chrome `1440×900` & `402×874` chart audit findings (`NorthIndianChart.tsx`, `SouthIndianChart.tsx`, `KundaliWorkspace.tsx`).

## Global Constraints
- **Zero silent planet drops**: Stelliums of `5–9` planets in one house/sign must all render visibly inside the SVG chamber/cell.
- **Dual-theme parity**: Both `NorthIndianChart` and `SouthIndianChart` must adapt automatically to Warm Sacred Parchment Light Mode (`[data-theme="light"]`) and Observatory Dark Mode using CSS tokens, never hardcoded `#0f172a` or `#fde047`.
- **Keyboard accessibility**: Every interactive house/sign SVG group must support `role="button"`, `tabIndex={0}`, `aria-label`, and `Enter`/`Space` activation.
- **No horizontal overflow at `402px`**: Side-by-side `D1–D60` charts must stack cleanly below `960px` with `0px` horizontal overflow.

## Review Focus
- **Corner-triangle stelliums (`H2, H3, H5, H6, H8, H9, H11, H12`)**: 4+ planets in a narrow triangular house must not clip across diagonal chamber lines (`130,130` / `390,130` / `130,390` / `390,390`).
- **Simultaneous Retro (`℞`) + Dignity (`↑`/`↓`/`★`)**: Dual markers in a single pill must maintain `>= 12px` center-to-center separation so glyphs never touch.
- **South Indian 5–7 planet stelliums**: Switching from 1-column to 2-column badge grid must keep every planet inside the `cellSize` square bounds.
- **Independent `rightVarga` state**: Changing the right-hand chart from `D9` to `D10` must not reset or mutate `leftVarga` (`D1`) or `PlanetsTable` unless explicitly selected.

---

### Task 1: Pure Chart Geometry Helper & Corner-Triangle / Stellium Tests

**Files:**
- Create: `web/src/lib/chart/layout.ts`
- Test: `web/src/lib/chart/layout.test.ts`

**Interfaces:**
- Produces: `isCornerHouse(house: number): boolean`, `getNorthIndianPillLayout(house: number, count: number, hasDegree: boolean): { cols: 1 | 2; pillW: number; pillH: number; stepY: number; colOffsetX: number }`, `getSouthIndianCellLayout(count: number, cellSize: number): { cols: 1 | 2; pillW: number; pillH: number; stepY: number; startY: number }`.

- [ ] **Step 1: Write failing unit tests in `web/src/lib/chart/layout.test.ts`**
  Assert:
  - Corner houses (`[2, 3, 5, 6, 8, 9, 11, 12]`) with `count = 4` return `cols === 2` with `colOffsetX * 2 + pillW <= 148` (safe inside corner triangles), while diamond houses (`[1, 4, 7, 10]`) keep `pillW = 88`.
  - South Indian `count = 6` at `cellSize = 115` returns `cols === 2` and all rows fit within `y < cellSize - 8` (zero silent drops).
- [ ] **Step 2: Run `cd web && node --experimental-strip-types src/lib/chart/layout.test.ts`** -> Expected: FAIL (`ERR_MODULE_NOT_FOUND`).
- [ ] **Step 3: Implement `web/src/lib/chart/layout.ts`** with clean pure layout math.
- [ ] **Step 4: Re-run `layout.test.ts`** -> Expected: PASS.
- [ ] **Step 5: Commit** `feat(chart): add unit-tested North/South Indian chamber layout helpers`.

---

### Task 2: Fix `NorthIndianChart.tsx` Corner Clipping & `℞`+Dignity Spacing

**Files:**
- Modify: `web/src/components/NorthIndianChart.tsx`
- Consumes: `getNorthIndianPillLayout` from `@/lib/chart/layout`

- [ ] **Step 1: Wire `getNorthIndianPillLayout(ch.house, n, hasDegree)`** in `NorthIndianChart.tsx` so corner triangles use compact 2-column pills (`pillW = 66, colOffsetX = 35`) when `n >= 4` and diamond houses keep generous pills.
- [ ] **Step 2: Widen dual `℞` + dignity separation** from `badgeX ± 5` to `badgeX ± 6.5` (`13px` center-to-center).
- [ ] **Step 3: Run `cd web && npx tsc --noEmit && npm run lint`** -> Expected: `0` errors.
- [ ] **Step 4: Commit** `fix(chart): prevent corner-triangle pill clipping and widen retro/dignity spacing`.

---

### Task 3: Theme-Tokenize `SouthIndianChart.tsx`, Fix Stellium Wrapping & Add Keyboard A11y

**Files:**
- Modify: `web/src/components/SouthIndianChart.tsx`
- Consumes: `getSouthIndianCellLayout` from `@/lib/chart/layout`

- [ ] **Step 1: Replace hardcoded dark colors** (`#0f172a`, `#fde047`, `rgba(248, 250, 252, 0.85)`) with `var(--chart-bg)`, `var(--chart-grid-stroke)`, `var(--chart-pill-bg)`, `var(--gold-vivid)`, `var(--text-high)`, `var(--text-mid)`.
- [ ] **Step 2: Replace `if (badgeY > cellSize - 40) return null;` truncation** with `getSouthIndianCellLayout(planets.length, cellSize)` 2-column grid wrapping, and bump sign sub-label from `8.5px` to `10px`.
- [ ] **Step 3: Add keyboard accessibility** (`role="button"`, `tabIndex={0}`, `aria-label`, `Enter`/`Space` `onKeyDown`) to each clickable sign cell `<g>`.
- [ ] **Step 4: Run `cd web && npx tsc --noEmit && npm run lint`** -> Expected: `0` errors.
- [ ] **Step 5: Commit** `fix(chart): theme-tokenize SouthIndianChart, wrap stelliums, and add keyboard nav`.

---

### Task 4: Wire Independent Right-Chart Varga Selector in `KundaliWorkspace.tsx`

**Files:**
- Modify: `web/src/components/KundaliWorkspace.tsx`

- [ ] **Step 1: Add `const [rightVarga, setRightVarga] = useState("D9");`** in `KundaliWorkspace.tsx` and pass `selectedVarga={rightVarga}` + `onVargaChange={setRightVarga}` to the right-hand `KundaliView` (updating the card header badge dynamically from `VARGA_NAMES[rightVarga]`).
- [ ] **Step 2: Run full frontend verification**:
  `cd web && node --experimental-strip-types src/lib/chart/layout.test.ts && node --experimental-strip-types src/lib/workspaceRouting.test.ts && npm run test:i18n && npm run test:lib && npx tsc --noEmit && npm run lint`
  Expected: All tests pass, `0` TS/ESLint errors.
- [ ] **Step 3: Commit** `feat(kundali): allow independent D1-D60 varga selection on right comparison chart`.
