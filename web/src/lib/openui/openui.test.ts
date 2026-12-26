import test from "node:test";
import assert from "node:assert/strict";
import { extractOpenUIText, isOpenUIResponse, normalizeOpenUIResponse } from "./schemas.ts";

test("isOpenUIResponse detects root = VedicReading", () => {
  assert.equal(isOpenUIResponse('root = VedicReading("T", "S", "L", [])'), true);
  assert.equal(isOpenUIResponse('```openui\nroot = VedicReading("T", "S", "L", [])\n```'), true);
  assert.equal(isOpenUIResponse("### Classical Overview\nSun is in 10th house."), false);
  assert.equal(isOpenUIResponse(""), false);
});

test("normalizeOpenUIResponse strips optional code fences", () => {
  const raw = '```openui\nroot = VedicReading("T", "S", "L", [])\n```';
  assert.equal(normalizeOpenUIResponse(raw), 'root = VedicReading("T", "S", "L", [])');
  assert.equal(normalizeOpenUIResponse('root = VedicReading("T", "S", "L", [])'), 'root = VedicReading("T", "S", "L", [])');
});

test("normalizeOpenUIResponse drops prose before the root line", () => {
  const raw = 'Here is your reading:\nroot = VedicReading("T", "S", "L", [])\n';
  assert.equal(normalizeOpenUIResponse(raw), 'root = VedicReading("T", "S", "L", [])');
});

test("extractOpenUIText returns readable text, not the raw program", () => {
  const program = [
    'root = VedicReading("Career Reading", "Steady growth lies ahead.", "Lahiri", [s1, g1, f1])',
    's1 = SectionBlock("Current Period", "Rahu Mahadasha is running now.", [g1])',
    'g1 = GrahaCard("Jupiter", "Gemini", 10, "15.81 deg", "neutral", "Ardra Pada 3", false, "Strong career presence.")',
    'f1 = FollowUpChip("What about next year?")',
  ].join("\n");
  const text = extractOpenUIText(program);
  assert.match(text, /Career Reading/);
  assert.match(text, /Steady growth lies ahead\./);
  assert.match(text, /Current Period/);
  assert.match(text, /Jupiter in Gemini, House 10/);
  assert.match(text, /Strong career presence\./);
  assert.match(text, /What about next year\?/);
  assert.equal(text.includes("VedicReading("), false);
  assert.equal(text.includes("GrahaCard("), false);
});
