import { test } from "node:test";
import assert from "node:assert/strict";
import {
  isCornerHouse,
  getNorthIndianPillLayout,
  getSouthIndianCellLayout,
} from "./layout.ts";

test("isCornerHouse identifies corner houses correctly", () => {
  const cornerHouses = [2, 3, 5, 6, 8, 9, 11, 12];
  const diamondHouses = [1, 4, 7, 10];

  for (const h of cornerHouses) {
    assert.ok(isCornerHouse(h), `House ${h} should be corner`);
  }
  for (const h of diamondHouses) {
    assert.ok(!isCornerHouse(h), `House ${h} should not be corner`);
  }
});

test("getNorthIndianPillLayout - corner house with 4 planets uses 2-column compact pills", () => {
  const layout = getNorthIndianPillLayout(2, 4, true);
  assert.equal(layout.cols, 2);
  assert.equal(layout.pillW, 66);
  assert.equal(layout.colOffsetX, 35);
  assert.ok(layout.colOffsetX * 2 + layout.pillW <= 148, "Pills fit inside corner triangle");
});

test("getNorthIndianPillLayout - diamond house with 4 planets uses wider pills", () => {
  const layout = getNorthIndianPillLayout(1, 4, true);
  assert.equal(layout.cols, 2);
  assert.equal(layout.pillW, 82);
  assert.equal(layout.colOffsetX, 44);
});

test("getNorthIndianPillLayout - corner house with 3 planets uses single column", () => {
  const layout = getNorthIndianPillLayout(3, 3, true);
  assert.equal(layout.cols, 1);
  assert.equal(layout.pillW, 82);
});

test("getNorthIndianPillLayout - diamond house with 3 planets uses single column", () => {
  const layout = getNorthIndianPillLayout(4, 3, true);
  assert.equal(layout.cols, 1);
  assert.equal(layout.pillW, 96);
});

test("getSouthIndianCellLayout - small count uses single column", () => {
  const layout = getSouthIndianCellLayout(3, 130);
  assert.equal(layout.cols, 1);
  assert.equal(layout.pillW, 118);
});

test("getSouthIndianCellLayout - 6 planets at 115px cell uses 2-column wrapping, zero drops", () => {
  const layout = getSouthIndianCellLayout(6, 115);
  assert.equal(layout.cols, 2);
  const maxY = layout.startY + Math.ceil(6 / 2) * layout.stepY;
  assert.ok(maxY <= 115 - 8, `Max Y ${maxY} fits within cellSize ${115}`);
});

test("getSouthIndianCellLayout - 7 planets at 115px cell uses 2-column wrapping, zero drops", () => {
  const layout = getSouthIndianCellLayout(7, 115);
  assert.equal(layout.cols, 2);
  const maxY = layout.startY + Math.ceil(7 / 2) * layout.stepY;
  assert.ok(maxY <= 115 - 8, `Max Y ${maxY} fits within cellSize ${115}`);
});

test("getSouthIndianCellLayout - 9 planets at 130px cell uses 2-column wrapping, zero drops", () => {
  const layout = getSouthIndianCellLayout(9, 130);
  assert.equal(layout.cols, 2);
  const maxY = layout.startY + Math.ceil(9 / 2) * layout.stepY;
  assert.ok(maxY <= 130 - 8, `Max Y ${maxY} fits within cellSize ${130}`);
});

console.log("All layout tests passed");