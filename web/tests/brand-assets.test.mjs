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

const markSvg = fs.readFileSync(path.join(pub, "logo-mark.svg"), "utf8");
assert.match(markSvg, /r="21"/, "logo-mark.svg must include inner Surya corona ring (r=21)");
assert.match(markSvg, /<mask\b/, "logo-mark.svg must use <mask> for orbit depth");

const manifest = JSON.parse(fs.readFileSync(path.join(pub, "manifest.webmanifest"), "utf8"));
assert.equal(manifest.name, "Nakshatra");
assert.ok(Array.isArray(manifest.icons) && manifest.icons.length >= 2);
for (const png of ["apple-touch-icon.png", "icon-192.png", "icon-512.png"]) {
  const bytes = fs.statSync(path.join(pub, png)).size;
  assert.ok(bytes > 500 && bytes < 102400, `${png} size (${bytes}B) out of expected range`);
}

console.log("Brand asset & manifest checks passed.");
