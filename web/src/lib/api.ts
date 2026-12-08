import {
  BirthDataInput,
  BikramSambatDate,
  ChatMessage,
  ChartData,
  CompatibilityReport,
  DevanagariNomenclature,
  GregorianDate,
  MuhurthaReport,
  PanchangaData,
  PlaceResult,
  RAGAnswer,
  SearchReference,
  ValidationResult,
  TimezoneOffsetInfo,
  TransitReport,
  YogaResult,
  DomainPrediction,
  RemediesReport,
  VarshaphalInput,
  VarshaphalReport,
  KalsarpReport,
  SpecialLagnasReport,
  KalsarpInput,
  SpecialLagnasInput,
  ChakraReport,
  ChakraInput,
  RashiFalReport,
  RashiFalInput,
} from "./types";

import { normalizeChartData } from "./chartData";
import { getTenantHeaders } from "./tenant";
import type { AuthUser, UsageStatus } from "./authHelpers";

const AUTH_TOKEN_KEY = "nakshatra_auth_token";

export function getAuthToken(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return localStorage.getItem(AUTH_TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setAuthToken(token: string | null): void {
  if (typeof window === "undefined") return;
  try {
    if (token) {
      localStorage.setItem(AUTH_TOKEN_KEY, token);
    } else {
      localStorage.removeItem(AUTH_TOKEN_KEY);
    }
  } catch {}
}

export function buildApiHeaders(extra: Record<string, string> = {}): Record<string, string> {
  const headers: Record<string, string> = {
    ...getTenantHeaders(),
    ...extra,
  };
  const token = getAuthToken();
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  return headers;
}

const getApiBaseUrl = (): string => {
  if (typeof window !== "undefined") {
    if ((window as unknown as { __NAKSHATRA_API_URL__?: string }).__NAKSHATRA_API_URL__) {
      return (window as unknown as { __NAKSHATRA_API_URL__: string }).__NAKSHATRA_API_URL__!;
    }
    return "/api/py";
  }
  return process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8004";
};

export async function checkApiHealth(customUrl?: string): Promise<{ status: string; url: string }> {
  const urlsToTry = customUrl ? [customUrl] : [
    "/api/py",
    "http://127.0.0.1:8004",
    "http://localhost:8004",
    "http://127.0.0.1:8000",
  ];

  for (const url of urlsToTry) {
    try {
      const res = await fetch(`${url}/health`, { signal: AbortSignal.timeout(3000) });
      if (res.ok) {
        if (typeof window !== "undefined") {
          (window as unknown as { __NAKSHATRA_API_URL__: string }).__NAKSHATRA_API_URL__ = url;
        }
        return { status: "connected", url };
      }
    } catch {
      // try next
    }
  }
  return { status: "offline", url: getApiBaseUrl() };
}

export async function fetchChart(input: BirthDataInput): Promise<ChartData> {
  const baseUrl = getApiBaseUrl();
  const res = await fetch(`${baseUrl}/chart`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      year: input.year,
      month: input.month,
      day: input.day,
      hour: input.hour,
      minute: input.minute,
      second: input.second ?? 0,
      latitude: input.latitude,
      longitude: input.longitude,
      timezone: input.timezone,
      place_name: input.place_name,
      ayanamsa: input.ayanamsa || "jhora_lahiri",
      house_system: input.house_system || "WholeSign",
    }),
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Failed to calculate birth chart");
  }

  const json = await res.json();
  return normalizeChartData(json.data);
}

export async function fetchTransits(
  natal: BirthDataInput,
  transitDate?: string
): Promise<TransitReport> {
  const baseUrl = getApiBaseUrl();
  const body: Record<string, unknown> = {
    year: natal.year,
    month: natal.month,
    day: natal.day,
    hour: natal.hour,
    minute: natal.minute,
    second: natal.second ?? 0,
    latitude: natal.latitude,
    longitude: natal.longitude,
    timezone: natal.timezone,
  };

  if (transitDate) {
    body.transit_date = transitDate;
  }

  const res = await fetch(`${baseUrl}/transits`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Failed to calculate transits");
  }

  const json = await res.json();
  return json.data;
}

export async function fetchPanchanga(
  dateStr: string,
  timeStr: string,
  latitude: number,
  longitude: number,
  timezone: string
): Promise<PanchangaData> {
  const baseUrl = getApiBaseUrl();
  const [year, month, day] = dateStr.split("-").map(Number);
  const [hour, minute] = timeStr.split(":").map(Number);

  const res = await fetch(`${baseUrl}/panchanga`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      year,
      month,
      day,
      hour,
      minute,
      second: 0,
      latitude,
      longitude,
      timezone,
    }),
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Failed to calculate panchanga");
  }

  const json = await res.json();
  return json.data;
}

export async function fetchYogas(input: BirthDataInput): Promise<YogaResult[]> {
  const baseUrl = getApiBaseUrl();
  const res = await fetch(`${baseUrl}/yogas`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Failed to detect yogas");
  }

  const json = await res.json();
  return json.data;
}

export async function askConsultation(
  question: string,
  birth?: BirthDataInput,
  topK: number = 4,
  language: string = "en",
  uiMode: "markdown" | "openui" = "markdown",
  chatHistory?: ChatMessage[],
  sessionId?: string
): Promise<{ answer: RAGAnswer; references: SearchReference[] }> {
  const baseUrl = getApiBaseUrl();
  const body: Record<string, unknown> = {
    question,
    top_k: topK,
    index_dir: "index",
    language,
    ui_mode: uiMode,
  };

  if (birth) {
    body.birth = {
      year: birth.year,
      month: birth.month,
      day: birth.day,
      hour: birth.hour,
      minute: birth.minute,
      second: birth.second ?? 0,
      latitude: birth.latitude,
      longitude: birth.longitude,
      timezone: birth.timezone,
    };
  }

  if (chatHistory && chatHistory.length > 0) {
    body.chat_history = chatHistory;
  }

  if (sessionId) {
    body.session_id = sessionId;
  }

  const res = await fetch(`${baseUrl}/rag/ask`, {
    method: "POST",
    headers: buildApiHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(body),
  });

  if (!res.ok) {
    if (res.status === 404) {
      throw new Error("Scripture library not loaded");
    }
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Consultation query failed");
  }

  const json = await res.json();
  return {
    answer: json.data,
    references: json.references || [],
  };
}

export interface StreamHandlers {
  onInit?: (data: { model: string; references: SearchReference[] }) => void;
  onToken?: (token: string) => void;
  onDone?: (data: {
    citations: RAGAnswer["citations"];
    model: string;
    validation?: ValidationResult | null;
    cleaned_answer?: string;
  }) => void;
  onError?: (err: string) => void;
}

export async function askConsultationStream(
  question: string,
  handlers: StreamHandlers,
  birth?: BirthDataInput,
  topK: number = 4,
  signal?: AbortSignal,
  language: string = "en",
  uiMode: "markdown" | "openui" = "markdown",
  chatHistory?: ChatMessage[],
  sessionId?: string
): Promise<void> {
  const baseUrl = getApiBaseUrl();
  const body: Record<string, unknown> = {
    question,
    top_k: topK,
    index_dir: "index",
    language,
    ui_mode: uiMode,
  };
  if (sessionId) {
    body.session_id = sessionId;
  }

  if (birth) {
    body.birth = {
      year: birth.year,
      month: birth.month,
      day: birth.day,
      hour: birth.hour,
      minute: birth.minute,
      second: birth.second ?? 0,
      latitude: birth.latitude,
      longitude: birth.longitude,
      timezone: birth.timezone,
    };
  }

  if (chatHistory && chatHistory.length > 0) {
    body.chat_history = chatHistory;
  }

  const res = await fetch(`${baseUrl}/rag/ask/stream`, {
    method: "POST",
    headers: buildApiHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(body),
    signal,
  });

  if (!res.ok) {
    if (res.status === 429) {
      const errBody = await res.json().catch(() => ({}));
      const msg = errBody?.detail || "Daily AI consultation limit reached.";
      const err = new Error(msg) as Error & { status?: number };
      err.status = 429;
      throw err;
    }
    if (res.status === 404) {
      throw new Error("Scripture library not loaded");
    }
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Streaming consultation failed");
  }

  if (!res.body) {
    throw new Error("No response body returned for stream");
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  try {
    while (true) {
      if (signal?.aborted) {
        await reader.cancel().catch(() => {});
        break;
      }
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n\n");
      buffer = lines.pop() || "";

      for (const block of lines) {
        const trimmed = block.trim();
        if (!trimmed.startsWith("data: ")) continue;
        const jsonStr = trimmed.slice(6);
        try {
          const parsed = JSON.parse(jsonStr);
          if (parsed.type === "init") {
            handlers.onInit?.(parsed);
          } else if (parsed.type === "token") {
            handlers.onToken?.(parsed.token);
          } else if (parsed.type === "done") {
            handlers.onDone?.(parsed);
          } else if (parsed.type === "error") {
            handlers.onError?.(parsed.error);
          }
        } catch {
          // ignore parse errors on partial frames
        }
      }
    }
  } catch (err: unknown) {
    if ((err as Error)?.name === "AbortError" || signal?.aborted) {
      return;
    }
    throw err;
  }
}

export async function fetchCompatibility(
  bride: BirthDataInput,
  groom: BirthDataInput,
  brideName?: string,
  groomName?: string
): Promise<CompatibilityReport> {
  const baseUrl = getApiBaseUrl();
  const res = await fetch(`${baseUrl}/match/compatibility`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      bride: {
        year: bride.year,
        month: bride.month,
        day: bride.day,
        hour: bride.hour,
        minute: bride.minute,
        second: bride.second ?? 0,
        latitude: bride.latitude,
        longitude: bride.longitude,
        timezone: bride.timezone,
        place_name: bride.place_name,
        ayanamsa: bride.ayanamsa || "jhora_lahiri",
        house_system: bride.house_system || "WholeSign",
      },
      groom: {
        year: groom.year,
        month: groom.month,
        day: groom.day,
        hour: groom.hour,
        minute: groom.minute,
        second: groom.second ?? 0,
        latitude: groom.latitude,
        longitude: groom.longitude,
        timezone: groom.timezone,
        place_name: groom.place_name,
        ayanamsa: groom.ayanamsa || "jhora_lahiri",
        house_system: groom.house_system || "WholeSign",
      },
      bride_name: brideName,
      groom_name: groomName,
    }),
  });
  if (!res.ok) {
    const errText = await res.text();
    throw new Error(`Failed to calculate compatibility: ${res.status} ${errText}`);
  }
  const json = await res.json();
  return json.data;
}

export async function fetchMuhurtha(input: BirthDataInput): Promise<MuhurthaReport> {
  const baseUrl = getApiBaseUrl();
  const res = await fetch(`${baseUrl}/muhurtha`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      year: input.year,
      month: input.month,
      day: input.day,
      hour: input.hour,
      minute: input.minute,
      second: input.second ?? 0,
      latitude: input.latitude,
      longitude: input.longitude,
      timezone: input.timezone,
      ayanamsa: input.ayanamsa || "jhora_lahiri",
    }),
  });
  if (!res.ok) {
    const errText = await res.text();
    throw new Error(`Failed to calculate Muhurtha: ${res.status} ${errText}`);
  }
  const json = await res.json();
  return json.data;
}

export async function searchPlaces(query: string, limit: number = 8): Promise<PlaceResult[]> {
  const baseUrl = getApiBaseUrl();
  const res = await fetch(`${baseUrl}/geocode/search?q=${encodeURIComponent(query)}&limit=${limit}`);
  if (!res.ok) {
    return [];
  }
  return res.json();
}

export async function fetchTimezoneOffset(
  timezone: string,
  year: number,
  month: number,
  day: number,
  hour: number = 12,
  minute: number = 0
): Promise<TimezoneOffsetInfo | null> {
  const baseUrl = getApiBaseUrl();
  const url = `${baseUrl}/geocode/timezone?tz=${encodeURIComponent(timezone)}&year=${year}&month=${month}&day=${day}&hour=${hour}&minute=${minute}`;
  const res = await fetch(url);
  if (!res.ok) {
    return null;
  }
  return res.json();
}

export async function fetchBikramSambat(
  year: number,
  month: number,
  day: number
): Promise<BikramSambatDate | null> {
  const baseUrl = getApiBaseUrl();
  const res = await fetch(`${baseUrl}/calendar/bs?year=${year}&month=${month}&day=${day}`);
  if (!res.ok) return null;
  return res.json();
}

export async function fetchBsMonth(
  year: number,
  month: number
): Promise<BikramSambatDate[]> {
  const baseUrl = getApiBaseUrl();
  const res = await fetch(`${baseUrl}/calendar/bs/month?year=${year}&month=${month}`);
  if (!res.ok) return [];
  return res.json();
}

export async function fetchGregorianDate(
  year: number,
  month: number,
  day: number
): Promise<GregorianDate | null> {
  const baseUrl = getApiBaseUrl();
  const res = await fetch(`${baseUrl}/calendar/ad?year=${year}&month=${month}&day=${day}`);
  if (!res.ok) return null;
  return res.json();
}

export async function fetchNomenclature(): Promise<DevanagariNomenclature | null> {
  const baseUrl = getApiBaseUrl();
  const res = await fetch(`${baseUrl}/calendar/nomenclature`);
  if (!res.ok) return null;
  return res.json();
}

export async function fetchPredictions(
  input: BirthDataInput,
  domain?: string,
  includeTransits: boolean = true
): Promise<Record<string, DomainPrediction>> {
  const baseUrl = getApiBaseUrl();
  const res = await fetch(`${baseUrl}/predict`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      year: input.year,
      month: input.month,
      day: input.day,
      hour: input.hour,
      minute: input.minute,
      second: input.second || 0,
      latitude: input.latitude,
      longitude: input.longitude,
      timezone: input.timezone,
      place_name: input.place_name,
      ayanamsa: input.ayanamsa || "jhora_lahiri",
      house_system: input.house_system || "WholeSign",
      domain: domain || null,
      include_transits: includeTransits,
    }),
  });
  if (!res.ok) {
    throw new Error(`Failed to calculate prediction: ${res.statusText}`);
  }
  const json = await res.json();
  return json.data;
}

export async function fetchRemedies(
  input: BirthDataInput,
  includeTransits: boolean = true
): Promise<RemediesReport> {
  const baseUrl = getApiBaseUrl();
  const res = await fetch(`${baseUrl}/remedies`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      year: input.year,
      month: input.month,
      day: input.day,
      hour: input.hour,
      minute: input.minute,
      second: input.second || 0,
      latitude: input.latitude,
      longitude: input.longitude,
      timezone: input.timezone,
      place_name: input.place_name,
      ayanamsa: input.ayanamsa || "jhora_lahiri",
      house_system: input.house_system || "WholeSign",
      include_transits: includeTransits,
    }),
  });
  if (!res.ok) {
    throw new Error(`Failed to calculate remedies: ${res.statusText}`);
  }
  const json = await res.json();
  return json.data;
}

export async function fetchVarshaphal(
  input: VarshaphalInput
): Promise<VarshaphalReport> {
  const baseUrl = getApiBaseUrl();
  const res = await fetch(`${baseUrl}/varshaphal`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      year: input.year,
      month: input.month,
      day: input.day,
      hour: input.hour,
      minute: input.minute,
      second: input.second || 0,
      latitude: input.latitude,
      longitude: input.longitude,
      timezone: input.timezone,
      place_name: input.place_name,
      target_year: input.target_year ?? null,
      ayanamsa: input.ayanamsa || "jhora_lahiri",
      house_system: input.house_system || "WholeSign",
    }),
  });
  if (!res.ok) {
    throw new Error(`Failed to calculate Varshaphal: ${res.statusText}`);
  }
  const json = await res.json();
  return json.data;
}

export async function fetchKalsarp(
  input: KalsarpInput
): Promise<KalsarpReport> {
  const baseUrl = getApiBaseUrl();
  const res = await fetch(`${baseUrl}/kalsarp`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      year: input.year,
      month: input.month,
      day: input.day,
      hour: input.hour,
      minute: input.minute,
      second: input.second || 0,
      latitude: input.latitude,
      longitude: input.longitude,
      timezone: input.timezone,
      place_name: input.place_name,
      ayanamsa: input.ayanamsa || "jhora_lahiri",
      house_system: input.house_system || "WholeSign",
    }),
  });
  if (!res.ok) {
    throw new Error(`Failed to calculate Kalsarp: ${res.statusText}`);
  }
  const json = await res.json();
  return json.data;
}

export async function fetchSpecialLagnas(
  input: SpecialLagnasInput
): Promise<SpecialLagnasReport> {
  const baseUrl = getApiBaseUrl();
  const res = await fetch(`${baseUrl}/special-lagnas`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      year: input.year,
      month: input.month,
      day: input.day,
      hour: input.hour,
      minute: input.minute,
      second: input.second || 0,
      latitude: input.latitude,
      longitude: input.longitude,
      timezone: input.timezone,
      place_name: input.place_name,
      ayanamsa: input.ayanamsa || "jhora_lahiri",
      house_system: input.house_system || "WholeSign",
    }),
  });
  if (!res.ok) {
    throw new Error(`Failed to calculate special lagnas: ${res.statusText}`);
  }
  const json = await res.json();
  return json.data;
}

export async function fetchChakra(
  input: ChakraInput
): Promise<ChakraReport> {
  const baseUrl = getApiBaseUrl();
  const res = await fetch(`${baseUrl}/chakra`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      year: input.year,
      month: input.month,
      day: input.day,
      hour: input.hour,
      minute: input.minute,
      second: input.second || 0,
      latitude: input.latitude,
      longitude: input.longitude,
      timezone: input.timezone,
      place_name: input.place_name,
      ayanamsa: input.ayanamsa || "jhora_lahiri",
      house_system: input.house_system || "WholeSign",
    }),
  });
  if (!res.ok) {
    throw new Error(`Failed to calculate chakra: ${res.statusText}`);
  }
  const json = await res.json();
  return json.data;
}

export async function fetchRashiFal(
  input: RashiFalInput
): Promise<RashiFalReport> {
  const baseUrl = getApiBaseUrl();
  const res = await fetch(`${baseUrl}/rashi-fal`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      year: input.year,
      month: input.month,
      day: input.day,
      hour: input.hour,
      minute: input.minute,
      second: input.second || 0,
      latitude: input.latitude,
      longitude: input.longitude,
      timezone: input.timezone,
      place_name: input.place_name,
      period: input.period || "daily",
      reference_date: input.reference_date ?? null,
      ayanamsa: input.ayanamsa || "jhora_lahiri",
      house_system: input.house_system || "WholeSign",
    }),
  });
  if (!res.ok) {
    throw new Error(`Failed to calculate Rashi Fal: ${res.statusText}`);
  }
  const json = await res.json();
  return json.data;
}

export interface ExtendedDashaPeriod {
  yogini?: string;
  lord: string;
  start: string;
  end: string;
  duration_years: number;
  level: number;
  subs?: ExtendedDashaPeriod[];
}

export interface ExtendedDashaSystem {
  system: "Yogini" | "Tribhagi";
  mode?: "balanced" | "unbalanced";
  total_cycle_years: number;
  starting_yogini?: string;
  current_md?: ExtendedDashaPeriod | null;
  current_ad?: ExtendedDashaPeriod | null;
  mahadashas: ExtendedDashaPeriod[];
}

export interface ExtendedDashasReport {
  yogini: ExtendedDashaSystem;
  tribhagi_balanced: ExtendedDashaSystem;
  tribhagi_unbalanced: ExtendedDashaSystem;
}

export async function fetchExtendedDashas(
  input: BirthDataInput
): Promise<ExtendedDashasReport> {
  const baseUrl = getApiBaseUrl();
  const res = await fetch(`${baseUrl}/dashas/extended`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      year: input.year,
      month: input.month,
      day: input.day,
      hour: input.hour,
      minute: input.minute,
      second: input.second || 0,
      latitude: input.latitude,
      longitude: input.longitude,
      timezone: input.timezone,
      place_name: input.place_name,
      ayanamsa: input.ayanamsa || "jhora_lahiri",
      house_system: input.house_system || "WholeSign",
    }),
  });
  if (!res.ok) {
    throw new Error(`Failed to fetch extended dashas: ${res.statusText}`);
  }
  const json = await res.json();
  return json.data;
}

export interface DoshaCenterReport {
  mangalik: {
    is_manglik: boolean;
    severity: string;
    score: number;
    afflicted_houses_lagna: number[];
    afflicted_houses_moon: number[];
    afflicted_houses_venus: number[];
    cancellations: string[];
    is_cancelled: boolean;
  };
  sade_sati: {
    natal_moon_sign: string;
    transit_saturn_sign: string;
    sade_sati_active: boolean;
    dhaiya_active: boolean;
    phase: string;
    house_from_moon: number;
  };
  kalsarp: {
    has_kalsarp: boolean;
    classification?: string;
    kalsarp_type?: string | null;
    rahu_house?: number;
    ketu_house?: number;
    description?: string;
  };
}

export async function fetchDoshas(
  input: BirthDataInput
): Promise<DoshaCenterReport> {
  const baseUrl = getApiBaseUrl();
  const res = await fetch(`${baseUrl}/doshas`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      year: input.year,
      month: input.month,
      day: input.day,
      hour: input.hour,
      minute: input.minute,
      second: input.second || 0,
      latitude: input.latitude,
      longitude: input.longitude,
      timezone: input.timezone,
      place_name: input.place_name,
      ayanamsa: input.ayanamsa || "jhora_lahiri",
      house_system: input.house_system || "WholeSign",
    }),
  });
  if (!res.ok) {
    throw new Error(`Failed to fetch dosha analysis: ${res.statusText}`);
  }
  const json = await res.json();
  return json.data;
}

export interface SapanaEntry {
  id: string;
  category: string;
  polarity: "auspicious" | "cautionary" | "mixed";
  title_en: string;
  title_ne: string;
  keywords: string[];
  meaning_en: string;
  meaning_ne: string;
  source: string;
}

export async function fetchSapanaFal(
  query: string = "",
  category: string = "all"
): Promise<SapanaEntry[]> {
  const baseUrl = getApiBaseUrl();
  const params = new URLSearchParams();
  if (query.trim()) params.set("q", query.trim());
  if (category && category !== "all") params.set("category", category);
  const res = await fetch(`${baseUrl}/sapana-fal?${params.toString()}`);
  if (!res.ok) {
    throw new Error(`Failed to fetch Sapana Fal: ${res.statusText}`);
  }
  const json = await res.json();
  return json.data || [];
}

export interface ProactiveAlert {
  kind: string;
  title: string;
  detail: string;
}

export async function fetchProactiveAlerts(
  birth: BirthDataInput,
  sessionId?: string
): Promise<ProactiveAlert[]> {
  const baseUrl = getApiBaseUrl();
  const res = await fetch(`${baseUrl}/ai/alerts`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      birth: {
        year: birth.year,
        month: birth.month,
        day: birth.day,
        hour: birth.hour,
        minute: birth.minute,
        second: birth.second ?? 0,
        latitude: birth.latitude,
        longitude: birth.longitude,
        timezone: birth.timezone,
        place_name: birth.place_name,
        ayanamsa: birth.ayanamsa || "jhora_lahiri",
        house_system: birth.house_system || "WholeSign",
      },
      session_id: sessionId,
    }),
  });
  if (!res.ok) return [];
  const json = await res.json();
  return json.data?.alerts || [];
}

export interface ProactiveAlertsData {
  alerts: ProactiveAlert[];
  snapshot: Record<string, unknown>;
  baseline_known: boolean;
  chart_hash: string;
}

export async function fetchProactiveAlertsFull(
  birth: BirthDataInput,
  sessionId?: string
): Promise<ProactiveAlertsData> {
  const baseUrl = getApiBaseUrl();
  const res = await fetch(`${baseUrl}/ai/alerts`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      birth: {
        year: birth.year,
        month: birth.month,
        day: birth.day,
        hour: birth.hour,
        minute: birth.minute,
        second: birth.second ?? 0,
        latitude: birth.latitude,
        longitude: birth.longitude,
        timezone: birth.timezone,
        place_name: birth.place_name,
        ayanamsa: birth.ayanamsa || "jhora_lahiri",
        house_system: birth.house_system || "WholeSign",
      },
      session_id: sessionId,
    }),
  });
  if (!res.ok) return { alerts: [], snapshot: {}, baseline_known: false, chart_hash: "default" };
  const json = await res.json();
  return {
    alerts: json.data?.alerts || [],
    snapshot: json.data?.snapshot || {},
    baseline_known: Boolean(json.data?.baseline_known),
    chart_hash: json.data?.chart_hash || "default",
  };
}

export async function acknowledgeAlerts(
  sessionId: string,
  chartHash: string,
  snapshot: Record<string, unknown>
): Promise<boolean> {
  const baseUrl = getApiBaseUrl();
  const res = await fetch(`${baseUrl}/ai/alerts/acknowledge`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session_id: sessionId, chart_hash: chartHash, snapshot }),
  });
  if (!res.ok) return false;
  const json = await res.json();
  return Boolean(json.success);
}

export interface RemedyPlanStep {
  planet: string;
  house: number;
  severity: string;
  action: string;
  seva: string;
  savdhani: string;
  frequency: string;
  duration_days: number;
  start_date: string;
  end_date: string;
  dasha_window_end: string;
}

export interface RemedyPlan {
  active_dasha: string;
  start_date: string;
  end_date: string;
  duration_days: number;
  steps: RemedyPlanStep[];
  explanation: string;
  explanation_source: "llm" | "template";
  message: string;
}

function birthBody(birth: BirthDataInput): Record<string, unknown> {
  return {
    year: birth.year,
    month: birth.month,
    day: birth.day,
    hour: birth.hour,
    minute: birth.minute,
    second: birth.second ?? 0,
    latitude: birth.latitude,
    longitude: birth.longitude,
    timezone: birth.timezone,
    place_name: birth.place_name,
    ayanamsa: birth.ayanamsa || "jhora_lahiri",
    house_system: birth.house_system || "WholeSign",
  };
}

export async function fetchRemedyPlan(
  birth: BirthDataInput,
  sessionId?: string
): Promise<RemedyPlan> {
  const baseUrl = getApiBaseUrl();
  const res = await fetch(`${baseUrl}/ai/remedy-plan`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ birth: birthBody(birth), session_id: sessionId }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Failed to build remedy plan");
  }
  const json = await res.json();
  return json.data;
}

export async function fetchSavedRemedyPlan(
  birth: BirthDataInput,
  sessionId: string
): Promise<RemedyPlan | null> {
  const baseUrl = getApiBaseUrl();
  const q = new URLSearchParams({
    session_id: sessionId,
    year: String(birth.year),
    month: String(birth.month),
    day: String(birth.day),
    hour: String(birth.hour),
    minute: String(birth.minute),
    latitude: String(birth.latitude),
    longitude: String(birth.longitude),
    timezone: birth.timezone,
  });
  const res = await fetch(`${baseUrl}/ai/remedy-plan?${q.toString()}`);
  if (!res.ok) return null;
  const json = await res.json();
  return json.success ? json.data : null;
}

export interface MuhurthaWindow {
  date: string;
  time: string;
  score: number;
  base_score: number;
  verdict: string;
  tara_bala: string;
  tara_favourable: boolean | null;
  event_suitable: boolean | null;
  abhijit_window: string;
  rahu_kalam: string;
  explanation: string;
}

export interface MuhurthaFinderResult {
  event_type: string;
  start_date: string;
  days_evaluated: number;
  windows_evaluated: number;
  top_windows: MuhurthaWindow[];
  trade_off_explanation: string;
  explanation_source: "llm" | "template";
}

export async function fetchMuhurthaFinder(
  eventType: string,
  startDate: string,
  days: number,
  birth: BirthDataInput
): Promise<MuhurthaFinderResult> {
  const baseUrl = getApiBaseUrl();
  const res = await fetch(`${baseUrl}/ai/muhurtha-finder`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      event_type: eventType,
      start_date: startDate,
      days,
      birth: birthBody(birth),
    }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Failed to find Muhurtha windows");
  }
  const json = await res.json();
  return json.data;
}

export interface CompatibilityExplanation {
  total_score: number;
  max_score: number;
  percentage: number;
  verdict: string;
  summary: string;
  matched_kootas: string[];
  mismatched_kootas: string[];
  ai_explanation: string;
  explanation_source: "llm" | "template";
}

export async function fetchCompatibilityExplain(
  bride: BirthDataInput,
  groom: BirthDataInput,
  brideName?: string,
  groomName?: string
): Promise<CompatibilityExplanation> {
  const baseUrl = getApiBaseUrl();
  const res = await fetch(`${baseUrl}/ai/compatibility-explain`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      bride: birthBody(bride),
      groom: birthBody(groom),
      bride_name: brideName,
      groom_name: groomName,
    }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Failed to explain compatibility");
  }
  const json = await res.json();
  return json.data;
}

export interface AuthResponsePayload {
  access_token: string;
  user: AuthUser;
  usage: UsageStatus;
}

export interface AuthMePayload {
  user: AuthUser | null;
  usage: UsageStatus;
  tenant: { tenant_id: string; display_name: string };
}

export async function fetchAuthMe(): Promise<AuthMePayload> {
  const baseUrl = getApiBaseUrl();
  const res = await fetch(`${baseUrl}/auth/me`, {
    headers: buildApiHeaders(),
  });
  if (!res.ok) {
    throw new Error("Failed to fetch auth state");
  }
  return res.json();
}

export async function registerUser(
  email: string,
  password: string,
  name: string = "",
): Promise<AuthResponsePayload> {
  const baseUrl = getApiBaseUrl();
  const res = await fetch(`${baseUrl}/auth/register`, {
    method: "POST",
    headers: buildApiHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({ email, password, name }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || "Registration failed");
  }
  return data;
}

export async function loginUser(
  email: string,
  password: string,
): Promise<AuthResponsePayload> {
  const baseUrl = getApiBaseUrl();
  const res = await fetch(`${baseUrl}/auth/login`, {
    method: "POST",
    headers: buildApiHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({ email, password }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || "Invalid email or password");
  }
  return data;
}

export async function loginWithGoogle(idToken: string): Promise<AuthResponsePayload> {
  const baseUrl = getApiBaseUrl();
  const res = await fetch(`${baseUrl}/auth/google`, {
    method: "POST",
    headers: buildApiHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({ id_token: idToken }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || "Google sign-in failed");
  }
  return data;
}

export async function createCheckoutSession(): Promise<string> {
  const baseUrl = getApiBaseUrl();
  const res = await fetch(`${baseUrl}/billing/checkout`, {
    method: "POST",
    headers: buildApiHeaders({ "Content-Type": "application/json" }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || "Unable to start checkout");
  }
  return String(data.checkout_url || "");
}

export interface SavedChartItem {
  id: string;
  label: string;
  birth: BirthDataInput;
  created_at: string;
}

export async function fetchSavedCharts(): Promise<SavedChartItem[]> {
  const baseUrl = getApiBaseUrl();
  const res = await fetch(`${baseUrl}/auth/charts`, {
    headers: buildApiHeaders(),
  });
  if (!res.ok) return [];
  const data = await res.json().catch(() => ({}));
  return Array.isArray(data.charts) ? data.charts : [];
}

export async function saveUserChart(
  label: string,
  birth: BirthDataInput,
): Promise<SavedChartItem> {
  const baseUrl = getApiBaseUrl();
  const res = await fetch(`${baseUrl}/auth/charts`, {
    method: "POST",
    headers: buildApiHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({ label, birth }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || "Unable to save chart");
  }
  return data;
}

export async function deleteUserChart(chartId: string): Promise<void> {
  const baseUrl = getApiBaseUrl();
  const res = await fetch(`${baseUrl}/auth/charts/${encodeURIComponent(chartId)}`, {
    method: "DELETE",
    headers: buildApiHeaders(),
  });
  if (!res.ok) {
    throw new Error("Unable to delete chart");
  }
}
