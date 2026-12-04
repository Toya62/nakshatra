export function isCornerHouse(house: number): boolean {
  return [2, 3, 5, 6, 8, 9, 11, 12].includes(house);
}

export function getNorthIndianPillLayout(
  house: number,
  count: number,
  hasDegree: boolean
): { cols: 1 | 2; pillW: number; pillH: number; stepY: number; colOffsetX: number } {
  const isCorner = isCornerHouse(house);

  if (count <= 3) {
    return {
      cols: 1,
      pillW: isCorner ? 82 : 96,
      pillH: 24,
      stepY: 28,
      colOffsetX: 0,
    };
  }

  if (isCorner) {
    return {
      cols: 2,
      pillW: 66,
      pillH: 22,
      stepY: 24,
      colOffsetX: 35,
    };
  }

  return {
    cols: 2,
    pillW: 82,
    pillH: 22,
    stepY: 24,
    colOffsetX: 44,
  };
}

export function getSouthIndianCellLayout(
  count: number,
  cellSize: number
): { cols: 1 | 2; pillW: number; pillH: number; stepY: number; startY: number } {
  const availableHeight = cellSize - 40;
  const minPillH = 16;
  const maxSingleColumn = Math.floor(availableHeight / (minPillH + 2));

  if (count <= maxSingleColumn) {
    return {
      cols: 1,
      pillW: cellSize - 12,
      pillH: minPillH,
      stepY: minPillH + 2,
      startY: 34,
    };
  }

  const rows = Math.ceil(count / 2);
  const stepY = Math.floor(availableHeight / rows);
  const pillH = Math.max(minPillH, Math.min(18, stepY - 2));
  const finalStepY = pillH + 2;

  return {
    cols: 2,
    pillW: Math.floor((cellSize - 18) / 2),
    pillH,
    stepY: finalStepY,
    startY: 32,
  };
}