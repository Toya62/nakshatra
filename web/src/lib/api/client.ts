import { getTenantHeaders } from "../tenant.ts";

const AUTH_TOKEN_KEY = "nakshatra_auth_token";
export const DEFAULT_TIMEOUT_MS = 20_000;

export function formatFetchError(err: unknown, label: string): string {
  if (err instanceof Error) {
    if (err.name === "TimeoutError" || /timed out/i.test(err.message)) {
      return `${label} request timed out. Please try again.`;
    }
    return err.message || `Failed to load ${label}`;
  }
  return `Failed to load ${label}`;
}

export function getClientHeaders(extra: Record<string, string> = {}): Record<string, string> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...getTenantHeaders(),
    ...extra,
  };
  if (typeof window !== "undefined") {
    try {
      const token = localStorage.getItem(AUTH_TOKEN_KEY);
      if (token) {
        headers["Authorization"] = `Bearer ${token}`;
      }
    } catch {}
  }
  return headers;
}

export async function fetchJsonWithTimeout<T>(
  url: string,
  init: RequestInit & { timeoutMs?: number; label?: string } = {},
): Promise<T> {
  const { timeoutMs = DEFAULT_TIMEOUT_MS, label = "Data", signal, headers, ...rest } = init;
  const timeoutSignal = AbortSignal.timeout(timeoutMs);
  const combinedSignal = signal
    ? AbortSignal.any([signal, timeoutSignal])
    : timeoutSignal;

  try {
    const res = await fetch(url, {
      ...rest,
      headers: getClientHeaders((headers as Record<string, string>) || {}),
      signal: combinedSignal,
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body?.detail || `${label} failed (${res.status})`);
    }
    return (await res.json()) as T;
  } catch (err) {
    if (err instanceof Error && err.name === "AbortError" && !timeoutSignal.aborted) {
      throw err;
    }
    throw new Error(formatFetchError(err, label));
  }
}
