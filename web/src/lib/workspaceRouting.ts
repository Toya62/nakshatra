export type WorkspaceId = "today" | "kundali" | "timing" | "milan" | "consult";

export interface WorkspaceRoute {
  workspace: WorkspaceId;
  subTab: string;
}

export const WORKSPACE_DEFAULT_SUBTAB: Record<WorkspaceId, string> = {
  today: "patro",
  kundali: "overview",
  timing: "dasha",
  milan: "compatibility",
  consult: "ask",
};

const LEGACY_HASH_MAP: Record<string, WorkspaceRoute> = {
  // Today & Patro
  today: { workspace: "today", subTab: "patro" },
  calendar: { workspace: "today", subTab: "patro" },
  patro: { workspace: "today", subTab: "patro" },
  panchanga: { workspace: "today", subTab: "panchanga" },
  muhurtha: { workspace: "today", subTab: "muhurtha" },
  "rashi-fal": { workspace: "today", subTab: "rashi-fal" },

  // Kundali & Cheena
  kundali: { workspace: "kundali", subTab: "overview" },
  chart: { workspace: "kundali", subTab: "overview" },
  shadbala: { workspace: "kundali", subTab: "shadbala" },
  kp: { workspace: "kundali", subTab: "kp" },
  ashtakavarga: { workspace: "kundali", subTab: "ashtakavarga" },
  yogas: { workspace: "kundali", subTab: "yogas" },
  "special-lagnas": { workspace: "kundali", subTab: "special-lagnas" },
  chakra: { workspace: "kundali", subTab: "chakra" },
  varshaphal: { workspace: "kundali", subTab: "varshaphal" },
  cheena: { workspace: "kundali", subTab: "cheena" },

  // Dasha & Gochar
  timing: { workspace: "timing", subTab: "dasha" },
  dasha: { workspace: "timing", subTab: "dasha" },
  transits: { workspace: "timing", subTab: "transits" },

  // Match & Doshas
  milan: { workspace: "milan", subTab: "compatibility" },
  compatibility: { workspace: "milan", subTab: "compatibility" },
  doshas: { workspace: "milan", subTab: "doshas" },
  kalsarp: { workspace: "milan", subTab: "kalsarp" },

  // Consult & Upaya
  consult: { workspace: "consult", subTab: "ask" },
  remedies: { workspace: "consult", subTab: "remedies" },
  "sapana-fal": { workspace: "consult", subTab: "sapana-fal" },
};

export function resolveHashToWorkspace(rawHash: string | null | undefined): WorkspaceRoute | null {
  if (!rawHash) return null;
  const cleaned = rawHash.replace(/^#/, "").trim().toLowerCase();
  return LEGACY_HASH_MAP[cleaned] ?? null;
}

export function routeToHash(route: WorkspaceRoute): string {
  if (route.subTab === WORKSPACE_DEFAULT_SUBTAB[route.workspace]) {
    return route.workspace;
  }
  return route.subTab;
}
