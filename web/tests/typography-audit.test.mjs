import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

const webRoot = path.resolve(import.meta.dirname, "..");

const globalsCss = fs.readFileSync(
  path.join(webRoot, "src/app/globals.css"),
  "utf8"
);
const sidebarTsx = fs.readFileSync(
  path.join(webRoot, "src/components/Sidebar.tsx"),
  "utf8"
);
const northIndianChartTsx = fs.readFileSync(
  path.join(webRoot, "src/components/NorthIndianChart.tsx"),
  "utf8"
);

// 1. globals.css: [lang="ne"] rules & .tabular-nums
assert.match(
  globalsCss,
  /\[lang="ne"\]\s+body\s*\{[^}]*line-height:\s*1\.62/,
  'globals.css must define [lang="ne"] body with line-height: 1.62'
);
assert.match(
  globalsCss,
  /\[lang="ne"\]\s+body\s*\{[^}]*font-family:\s*var\(--font-devanagari\),\s*var\(--font-sans\)/,
  'globals.css must define [lang="ne"] body with font-family: var(--font-devanagari), var(--font-sans)'
);
assert.match(
  globalsCss,
  /\.tabular-nums\s*\{[^}]*font-variant-numeric:\s*tabular-nums/,
  "globals.css must define .tabular-nums with font-variant-numeric: tabular-nums"
);

// 2. Sidebar.tsx: no fontSize below 12px (no 10.5px, no 0.72rem)
assert.doesNotMatch(
  sidebarTsx,
  /10\.5px/,
  "Sidebar.tsx must not contain 10.5px"
);
assert.doesNotMatch(
  sidebarTsx,
  /0\.72rem/,
  "Sidebar.tsx must not contain 0.72rem"
);
for (const match of sidebarTsx.matchAll(/fontSize:\s*["']([^"']+)["']/g)) {
  const val = match[1].trim();
  if (val.endsWith("px")) {
    const px = Number.parseFloat(val);
    assert.ok(px >= 12, `Sidebar.tsx fontSize ${val} must be >= 12px`);
  } else if (val.endsWith("rem")) {
    const px = Number.parseFloat(val) * 16;
    assert.ok(px >= 12, `Sidebar.tsx fontSize ${val} (${px}px) must be >= 12px`);
  }
}

// 3. NorthIndianChart.tsx: no fontSize="7.5" and no raw 'Outfit' or 'JetBrains Mono' strings
assert.doesNotMatch(
  northIndianChartTsx,
  /fontSize="7\.5"/,
  'NorthIndianChart.tsx must not use fontSize="7.5"'
);
assert.doesNotMatch(
  northIndianChartTsx,
  /'Outfit'/,
  "NorthIndianChart.tsx must not hardcode 'Outfit'"
);
assert.doesNotMatch(
  northIndianChartTsx,
  /'JetBrains Mono'/,
  "NorthIndianChart.tsx must not hardcode 'JetBrains Mono'"
);

// 4. IBM Plex Sans instead of Outfit, and no gold-gradient-text on functional headings
const layoutTsx = fs.readFileSync(path.join(webRoot, "src/app/layout.tsx"), "utf8");
assert.match(layoutTsx, /IBM_Plex_Sans/, "layout.tsx must import IBM_Plex_Sans");
assert.doesNotMatch(layoutTsx, /\bOutfit\b/, "layout.tsx must not import Outfit");
assert.match(globalsCss, /--font-ibm-plex-sans/, "globals.css must reference --font-ibm-plex-sans");
assert.doesNotMatch(globalsCss, /--font-outfit/, "globals.css must not reference --font-outfit");

for (const rel of [
  "src/app/page.tsx",
  "src/components/CompatibilityView.tsx",
  "src/components/TimelineView.tsx",
  "src/components/MuhurthaView.tsx",
]) {
  const src = fs.readFileSync(path.join(webRoot, rel), "utf8");
  assert.doesNotMatch(src, /gold-gradient-text/, `${rel} must not use gold-gradient-text on functional headings`);
}

console.log("Typography audit checks passed.");
