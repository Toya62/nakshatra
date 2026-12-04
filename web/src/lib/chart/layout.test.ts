import assert from "node:assert/strict";
import test from "node:test";
import {
  isCornerHouse,
  getNorthIndianPillLayout,
  getSouthIndianCellLayout,
} from "./layout.ts";

test("isCornerHouse identifies triangular corner chambers vs diamond chambers", () => {
  for (const h of [2, 3, 5, 6, 8, 9, 11, 12]) {
    assert.equal(isCornerHouse(h), true, `House ${h} should be corner`);
  }
  for (const h of [1, 4, 7, 10]) {
    assert.equal(isCornerHouse(h), false, `House ${h} should be diamond`);
  }
});

test("getNorthIndianPillLayout constrains 4+ planet pills inside corner triangles", () => {
  const corner4 = getNorthIndianPillLayout(2, 4, true);
  assert.equal(corner4.cols, 2);
  assert.ok(
    corner4.colOffsetX * 2 + corner4.pillW <= 148,
    `Corner span ${corner4.colOffsetX * 2 + corner4.pillW} exceeds 148`
  );

  const diamond4 = getNorthIndianPillLayout(1, 4, true);
  assert.equal(diamond4.cols, 2);
  assert.equal(diamond4.pillW, 88);
  assert.equal(diamond4.colOffsetX, 44);

  const singleWithDeg = getNorthIndianPillLayout(2, 1, true);
  assert.equal(singleWithDeg.cols, 1);
  assert.equal(singleWithDeg.pillW, 108);

  const singleNoDeg = getNorthIndianPillLayout(2, 1, false);
  assert.equal(singleNoDeg.cols, 1);
  assert.equal(singleNoDeg.pillW, 72);
});

test("getSouthIndianCellLayout wraps 5+ planet stelliums into 2 columns within cell bounds", () => {
  const layout4 = getSouthIndianCellLayout(4, 115);
  assert.equal(layout4.cols, 1);

  const layout6 = getSouthIndianCellLayout(6, 115);
  assert.equal(layout6.cols, 2);
  const rows = Math.ceil(6 / 2);
  const lastRowBottom = layout6.startY + (rows - 1) * layout6.stepY + layout6.pillH;
  assert.ok(lastRowBottom <= 115 - 4, `Last row bottom ${lastRowBottom} overflows 115px cell`);
});
