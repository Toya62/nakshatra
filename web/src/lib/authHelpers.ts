export interface AuthUser {
  id: string;
  tenant_id: string;
  email: string;
  name: string;
  tier: "free" | "pro";
  provider: "password" | "google";
  created_at: string;
}

export interface UsageStatus {
  tier: "guest" | "free" | "pro";
  used_today: number;
  daily_limit: number;
  remaining: number;
}

export function formatUsageLabel(usage: UsageStatus): string {
  if (usage.tier === "pro") {
    return `Pro · ${usage.remaining} / ${usage.daily_limit} left today`;
  }
  if (usage.tier === "free") {
    return `${usage.remaining} / ${usage.daily_limit} free readings left today`;
  }
  return `${usage.remaining} / ${usage.daily_limit} free trial readings left today`;
}
