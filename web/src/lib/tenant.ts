const TENANT_SLUG_RE = /^[a-z0-9][a-z0-9-]{0,47}$/;
const STORAGE_KEY = "nakshatra_tenant_id";

export interface TenantParts {
  queryTenant?: string | null;
  storedTenant?: string | null;
  envTenant?: string | null;
}

export function isValidTenantSlug(value: string | null | undefined): value is string {
  return Boolean(value && TENANT_SLUG_RE.test(value.trim()));
}

export function resolveTenantIdFromParts(parts: TenantParts): string {
  const candidates = [parts.queryTenant, parts.storedTenant, parts.envTenant];
  for (const cand of candidates) {
    const cleaned = cand?.trim();
    if (isValidTenantSlug(cleaned)) {
      return cleaned;
    }
  }
  return "default";
}

export function resolveTenantId(): string {
  if (typeof window === "undefined") {
    const envTid = process.env.NEXT_PUBLIC_TENANT_ID;
    return isValidTenantSlug(envTid) ? envTid.trim() : "default";
  }
  let queryTenant: string | null = null;
  let storedTenant: string | null = null;
  try {
    const params = new URLSearchParams(window.location.search);
    queryTenant = params.get("tenant");
    if (isValidTenantSlug(queryTenant)) {
      localStorage.setItem(STORAGE_KEY, queryTenant.trim());
    }
    storedTenant = localStorage.getItem(STORAGE_KEY);
  } catch {
    // Ignore storage errors in restricted contexts
  }
  return resolveTenantIdFromParts({
    queryTenant,
    storedTenant,
    envTenant: process.env.NEXT_PUBLIC_TENANT_ID ?? null,
  });
}

export function getTenantHeaders(): Record<string, string> {
  return { "X-Tenant-Id": resolveTenantId() };
}
