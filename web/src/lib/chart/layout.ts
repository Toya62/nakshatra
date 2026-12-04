const CORNER_HOUSES = new Set([2, 3, 5, 6, 8, 9, 11, 12]);

export interface NorthIndianPillLayout {
  cols: 1 | 2;
  pillW: number;
  pillH: number;
  stepY: number;
  colOffsetX: number;
}

export interface SouthIndianCellLayout {
  cols: 1 | 2;
  pillW: number;
  pillH: number;
  stepY: number;
  startY: number;
  colGap: number;
}

export function isCornerHouse(house: number): boolean {
  return CORNER_HOUSES.has(house);
}

export function getNorthIndianPillLayout(
  house: number,
  count: number,
  hasDegree: boolean = true
): NorthIndianPillLayout {
  if (count <= 3) {
    return {
      cols: 1,
      pillW: hasDegree ? 108 : 72,
      pillH: 27,
      stepY: 30,
      colOffsetX: 0,
    };
  }

  if (isCornerHouse(house)) {
    return {
      cols: 2,
      pillW: 66,
      pillH: 21,
      stepY: 23,
      colOffsetX: 35,
    };
  }

  return {
    cols: 2,
    pillW: 88,
    pillH: 23,
    stepY: 25,
    colOffsetX: 44,
  };
}

export function getSouthIndianCellLayout(
  count: number,
  cellSize: number
): SouthIndianCellLayout {
  const startY = 34;
  if (count <= 4) {
    return {
      cols: 1,
      pillW: Math.max(40, cellSize - 12),
      pillH: 16,
      stepY: 18,
      startY,
      colGap: 0,
    };
  }

  const colGap = 4;
  const pillW = Math.max(36, Math.floor((cellSize - 12 - colGap) / 2));
  return {
    cols: 2,
    pillW,
    pillH: 16,
    stepY: 18,
    startY,
    colGap,
  };
}
