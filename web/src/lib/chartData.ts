import type { BirthDataInput, ChartData } from "./types.ts";

/**
 * Raw `/chart` payload as the backend actually returns it. The backend
 * `ChartData` (nakshatra/core.py) serializes birth input as `birth_data`
 * and ayanamsa as a plain string plus a numeric `ayanamsa_value`, while
 * the frontend `ChartData` type declares `birth` and
 * `ayanamsa: { name, value }`.
 */
export type RawChartData = Omit<ChartData, "birth" | "ayanamsa"> & {
  birth?: BirthDataInput;
  birth_data?: BirthDataInput;
  ayanamsa?: string | { name: string; value: string };
  ayanamsa_value?: number | string;
};

/**
 * Normalize a raw `/chart` response payload to the `ChartData` shape.
 * Without this, `chart.birth` is `undefined` at runtime and the Kundali
 * JSON export crashes in `buildFormattedChartExport`
 * (`chart.birth.house_system`), silently: `handleDownloadJSON` has no
 * error path, so the button just stops showing "Exporting..." and no
 * file downloads.
 */
export function normalizeChartData(data: RawChartData): ChartData {
  const ayanamsaName =
    typeof data.ayanamsa === "string"
      ? data.ayanamsa
      : (data.ayanamsa?.name ?? "jhora_lahiri");
  const ayanamsaValue =
    data.ayanamsa_value ??
    (typeof data.ayanamsa === "object" ? data.ayanamsa?.value : undefined) ??
    "";
  return {
    ...data,
    birth: (data.birth ?? data.birth_data) as BirthDataInput,
    ayanamsa: { name: ayanamsaName, value: String(ayanamsaValue) },
  };
}
