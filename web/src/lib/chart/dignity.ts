export interface DignityInfo {
  isExalted: boolean;
  isDebilitated: boolean;
  isOwnSign: boolean;
  symbol: string;
  label: string;
}

export function getGrahaDignity(planetName: string, signNum: number): DignityInfo {
  const norm = planetName.toLowerCase();
  if (norm.includes("sun")) {
    if (signNum === 1) return { isExalted: true, isDebilitated: false, isOwnSign: false, symbol: "↑", label: "Exalted" };
    if (signNum === 7) return { isExalted: false, isDebilitated: true, isOwnSign: false, symbol: "↓", label: "Debilitated" };
    if (signNum === 5) return { isExalted: false, isDebilitated: false, isOwnSign: true, symbol: "★", label: "Own Sign" };
  } else if (norm.includes("moon")) {
    if (signNum === 2) return { isExalted: true, isDebilitated: false, isOwnSign: false, symbol: "↑", label: "Exalted" };
    if (signNum === 8) return { isExalted: false, isDebilitated: true, isOwnSign: false, symbol: "↓", label: "Debilitated" };
    if (signNum === 4) return { isExalted: false, isDebilitated: false, isOwnSign: true, symbol: "★", label: "Own Sign" };
  } else if (norm.includes("mars")) {
    if (signNum === 10) return { isExalted: true, isDebilitated: false, isOwnSign: false, symbol: "↑", label: "Exalted" };
    if (signNum === 4) return { isExalted: false, isDebilitated: true, isOwnSign: false, symbol: "↓", label: "Debilitated" };
    if (signNum === 1 || signNum === 8) return { isExalted: false, isDebilitated: false, isOwnSign: true, symbol: "★", label: "Own Sign" };
  } else if (norm.includes("mercury")) {
    if (signNum === 6) return { isExalted: true, isDebilitated: false, isOwnSign: true, symbol: "↑", label: "Exalted" };
    if (signNum === 12) return { isExalted: false, isDebilitated: true, isOwnSign: false, symbol: "↓", label: "Debilitated" };
    if (signNum === 3) return { isExalted: false, isDebilitated: false, isOwnSign: true, symbol: "★", label: "Own Sign" };
  } else if (norm.includes("jupiter")) {
    if (signNum === 4) return { isExalted: true, isDebilitated: false, isOwnSign: false, symbol: "↑", label: "Exalted" };
    if (signNum === 10) return { isExalted: false, isDebilitated: true, isOwnSign: false, symbol: "↓", label: "Debilitated" };
    if (signNum === 9 || signNum === 12) return { isExalted: false, isDebilitated: false, isOwnSign: true, symbol: "★", label: "Own Sign" };
  } else if (norm.includes("venus")) {
    if (signNum === 12) return { isExalted: true, isDebilitated: false, isOwnSign: false, symbol: "↑", label: "Exalted" };
    if (signNum === 6) return { isExalted: false, isDebilitated: true, isOwnSign: false, symbol: "↓", label: "Debilitated" };
    if (signNum === 2 || signNum === 7) return { isExalted: false, isDebilitated: false, isOwnSign: true, symbol: "★", label: "Own Sign" };
  } else if (norm.includes("saturn")) {
    if (signNum === 7) return { isExalted: true, isDebilitated: false, isOwnSign: false, symbol: "↑", label: "Exalted" };
    if (signNum === 1) return { isExalted: false, isDebilitated: true, isOwnSign: false, symbol: "↓", label: "Debilitated" };
    if (signNum === 10 || signNum === 11) return { isExalted: false, isDebilitated: false, isOwnSign: true, symbol: "★", label: "Own Sign" };
  }
  return { isExalted: false, isDebilitated: false, isOwnSign: false, symbol: "", label: "" };
}
