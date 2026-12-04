import test from "node:test";
import assert from "node:assert/strict";
import { isOpenUIResponse, normalizeOpenUIResponse } from "./schemas.ts";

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
