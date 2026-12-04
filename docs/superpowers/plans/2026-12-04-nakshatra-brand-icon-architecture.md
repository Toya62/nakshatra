# Nakshatra Brand Icon & Multi-Platform Asset Architecture Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the legacy 888 KB `/app-icon.jpg` and hardcoded `NakshatraLogo.tsx` with a single-source-of-truth, theme-aware vector (`☉` Surya-Bindu + tilted Navagraha orbit + Kundali frame) and automated multi-platform icon pipeline (browser favicon, Apple Touch, PWA manifest, navbar React component, Cheena print header).

**Architecture:** Author a canonical, pure-SVG mark (`logo-mark.svg`) with CSS-token-friendly styling and mask-based orbit depth, derive a simplified `16px–32px` `favicon.svg` + dark/light variants, generate exact PNG targets (`apple-touch-icon.png`, `icon-192.png`, `icon-512.png`), and wire them through `web/src/app/layout.tsx` and `web/src/components/NakshatraLogo.tsx` using React `useId()` to prevent SVG gradient ID collisions.

**Tech Stack:** Next.js 16 App Router (`Metadata` API), React 19 (`useId`), SVG 1.1 (`<mask>`, CSS variables), `sips` / `qlmanage` (or `sharp`) for PNG export, TypeScript.

**Spec:** User-approved brand direction: warm parchment (`#FAF6EE`) + burnished bronze (`#9A5B13`) Light Mode, espresso-charcoal (`#1C1715`) + copper-gold (`#D4A36A`) Dark Mode, Kundali square frame with corner ticks, refined `☉` Surya-Bindu core, and tilted 3-bead Navagraha orbit (no text in icons).

## Global Constraints
- **Zero text inside icons (`<= 64px`)**: Browser favicons, Apple Touch icons, and navbar marks must omit `"Nakshatra"` / `"नक्षत्र"` wordmarks.
- **Single-source SVG**: All raster icons (`180x180`, `192x192`, `512x512`) must be generated from the canonical SVGs in `web/public/`, never hand-edited separately.
- **Dual-theme contrast**: Light Mode bronze (`#9A5B13` on `#FAF6EE`) and Dark Mode gold (`#D4A36A` on `#1C1715`) must both meet `>= 4.5:1` / `>= 3:1` graphical contrast.
- **Zero duplicate SVG `<defs>` IDs**: Every inline `<svg>` in React components must scope `<linearGradient>` and `<mask>` IDs via `React.useId()`.
- **Payload budget**: Replace `888 KB` `/app-icon.jpg` so total icon payload in `web/public/` stays `< 60 KB` combined.

## Review Focus
- **Duplicate `NakshatraLogo` mounts**: Rendering `NakshatraLogo` in both `Navbar` and `Sidebar`/`EmptyState` with static `id="nakshatra-gold-grad"` breaks `<defs>` if one unmounts; pin with a test asserting unique IDs per instance.
- **16px favicon legibility**: Thin 3-orbit hairlines blur into grey at `16x16` browser tab size; `favicon.svg` must use thickened strokes (`>= 10` units on `256` viewBox) and omit double-border hairlines.
- **iOS Apple Touch transparency**: iOS fills transparent PNG corners with black; `apple-touch-icon.png` (`180x180`) must have an opaque `#FAF6EE` or `#1C1715` background (no rounded-corner transparency).
- **Print stylesheet (`CheenaPrintView`)**: `NakshatraLogo` must render cleanly in black-and-white / grayscale print without dark-box background artifacts.
- **Browser theme mismatch**: Dark browser tab bars hide dark icons and light tab bars hide pale gold; `favicon.svg` must include a solid squircle backing (`#1C1715` or `#FAF6EE`) with subtle border.

---

### Task 1: Refine Canonical `☉` Surya-Bindu SVGs (`logo-mark.svg`, `favicon.svg`)

**Files:**
- Modify: `web/public/logo-mark.svg`
- Modify: `web/public/favicon.svg`
- Test: `web/tests/brand-assets.test.mjs` (or Node assertion script)

**Interfaces:**
- Produces: `web/public/logo-mark.svg` (`viewBox="0 0 256 256"`, transparent background, refined `☉` sun ring with inner solar-corona accent + front/back masked orbit + 3 beads)
- Produces: `web/public/favicon.svg` (`viewBox="0 0 256 256"`, opaque squircle backing, high-contrast simplified geometry for `16px–64px`)

- [ ] **Step 1: Write the failing asset validation test**

```js
// web/tests/brand-assets.test.mjs
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

const pub = path.resolve("public");
for (const file of ["logo-mark.svg", "favicon.svg"]) {
  const svg = fs.readFileSync(path.join(pub, file), "utf8");
  assert.match(svg, /viewBox="0 0 256 256"/, `${file} must use 256x256 viewBox`);
  assert.doesNotMatch(svg, /<text\b/, `${file} must not contain <text>`);
  assert.ok(Buffer.byteLength(svg) < 8192, `${file} must stay under 8KB`);
}
```

- [ ] **Step 2: Run test to verify it fails (or verify baseline)**

Run: `cd web && node tests/brand-assets.test.mjs`
Expected: FAIL if `tests/brand-assets.test.mjs` does not exist yet or fails new assertions (e.g., refined corona ring check).

- [ ] **Step 3: Refine `web/public/logo-mark.svg` and `web/public/favicon.svg`**

Refine the `☉` sun sign in both files:
- Keep the outer Kundali square + 4 corner bindu dots + 4 corner diagonal ticks.
- Upgrade `☉` from a plain flat ring to a sculpted astronomical Surya symbol: outer ring (`r="32"`, `stroke-width="9.5"`), subtle inner hairline corona ring (`r="21"`, `stroke-width="1.6"`, `opacity="0.65"` in `logo-mark.svg` only), and a crisp central Bindu (`r="7.5"`).
- Keep the tilted `rotate(-34 128 128)` orbit passing behind upper-left `☉` and in front of lower-right `☉` via `<mask>`.
- Ensure `favicon.svg` omits the thin inner `r="21"` corona and double outer border so `16px` stays razor-sharp.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd web && node tests/brand-assets.test.mjs`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add web/public/logo-mark.svg web/public/favicon.svg web/tests/brand-assets.test.mjs
git commit -m "feat(brand): refine Surya-Bindu SVGs for scalable mark and favicon"
```

---

### Task 2: Generate Multi-Platform PNGs & PWA Web Manifest

**Files:**
- Create: `web/public/manifest.webmanifest`
- Create: `web/public/apple-touch-icon.png` (`180x180`, opaque)
- Create: `web/public/icon-192.png` (`192x192`)
- Create: `web/public/icon-512.png` (`512x512`)
- Remove (after wiring): `web/public/app-icon.jpg`

**Interfaces:**
- Consumes: `web/public/favicon.svg`, `web/public/logo-mark.svg`
- Produces: PWA manifest + standard `180/192/512` PNG icons under `web/public/`

- [ ] **Step 1: Add manifest & PNG size assertions to `web/tests/brand-assets.test.mjs`**

Assert `manifest.webmanifest` parses as JSON with `name: "Nakshatra"`, `icons` containing `192x192` and `512x512`, and `apple-touch-icon.png` / `icon-192.png` / `icon-512.png` exist and are `< 30 KB` each.

- [ ] **Step 2: Run test to verify it fails**

Run: `cd web && node tests/brand-assets.test.mjs`
Expected: FAIL (`ENOENT` on `manifest.webmanifest` and PNGs).

- [ ] **Step 3: Export PNGs from SVG and create `web/public/manifest.webmanifest`**

Use `qlmanage -t -s 512` + `sips -z` (or `sharp`) to generate `icon-512.png`, `icon-192.png`, and opaque `apple-touch-icon.png` (`180x180`) from `favicon.svg`. Write `manifest.webmanifest` with `theme_color: "#1C1715"`, `background_color: "#FAF6EE"`, `display: "standalone"`.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd web && node tests/brand-assets.test.mjs`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add web/public/manifest.webmanifest web/public/apple-touch-icon.png web/public/icon-192.png web/public/icon-512.png web/tests/brand-assets.test.mjs
git commit -m "feat(brand): add PWA manifest and generated multi-size PNG icons"
```

---

### Task 3: Wire Metadata (`layout.tsx`) & Refactor `NakshatraLogo.tsx`

**Files:**
- Modify: `web/src/app/layout.tsx:12-15,46-53`
- Modify: `web/src/components/NakshatraLogo.tsx`
- Test: `web/tests/brand-assets.test.mjs` (or `npx tsc --noEmit`)

**Interfaces:**
- Consumes: `/favicon.svg`, `/apple-touch-icon.png`, `/manifest.webmanifest`
- Produces: `NakshatraLogo({ size?: number, className?: string, style?: React.CSSProperties })` using `useId()` and theme tokens (`var(--gold-primary)` / `var(--bg-input)`).

- [ ] **Step 1: Update `web/src/app/layout.tsx` metadata & viewport `themeColor`**

Replace `icon: "/app-icon.jpg"` and `apple: "/app-icon.jpg"` with:
- `icons: { icon: [{ url: "/favicon.svg", type: "image/svg+xml" }, { url: "/icon-192.png", sizes: "192x192", type: "image/png" }], apple: "/apple-touch-icon.png" }`
- `manifest: "/manifest.webmanifest"`
- Update `viewport.themeColor` light `#faf6ee` / dark `#1c1715`.

- [ ] **Step 2: Refactor `web/src/components/NakshatraLogo.tsx`**

Replace hardcoded `#ffd875` 8-pointed star with the new Kundali + `☉` Surya-Bindu + tilted orbit SVG, using `const uid = useId()` to namespace `<linearGradient id={`bronze-${uid}`}>` and `<mask id={`sun-depth-${uid}`}>`, and simplify detail automatically when `size <= 24`.

- [ ] **Step 3: Remove legacy `web/public/app-icon.jpg` and verify build**

Run: `cd web && rm -f public/app-icon.jpg && npx tsc --noEmit && npm run lint && npm run build`
Expected: PASS with 0 TypeScript/ESLint/Next.js build errors.

- [ ] **Step 4: Commit**

```bash
git add web/src/app/layout.tsx web/src/components/NakshatraLogo.tsx
git rm -q web/public/app-icon.jpg 2>/dev/null || true
git commit -m "feat(brand): wire SVG favicon, manifest, and scoped Surya-Bindu NakshatraLogo"
```
