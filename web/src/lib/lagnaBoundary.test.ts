import test from "node:test";
import assert from "node:assert/strict";
import { detectLagnaBoundary, shiftBirthMinutes } from "./lagnaBoundary.ts";

test("detectLagnaBoundary flags early and late cusps within 2 degrees", () => {
  const early = detectLagnaBoundary("Aries", 1.15);
  assert.ok(early);
  assert.equal(early.adjacentSign, "Pisces");
  assert.equal(early.direction, "early");
  assert.equal(early.shiftMinutes, -8);

  const late = detectLagnaBoundary("Aries", 28.85);
  assert.ok(late);
  assert.equal(late.adjacentSign, "Taurus");
  assert.equal(late.direction, "late");
  assert.equal(late.shiftMinutes, 8);

  assert.equal(detectLagnaBoundary("Leo", 14.5), null);
});

test("shiftBirthMinutes handles hour and day rollovers", () => {
  const shifted = shiftBirthMinutes(
    {
      year: 1992,
      month: 7,
      day: 15,
      hour: 23,
      minute: 56,
      latitude: 27.7,
      longitude: 85.3,
      timezone: "Asia/Kathmandu",
    },
    8,
  );
  assert.equal(shifted.day, 16);
  assert.equal(shifted.hour, 0);
  assert.equal(shifted.minute, 4);
});
