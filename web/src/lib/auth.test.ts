import test from "node:test";
import assert from "node:assert/strict";
import { formatUsageLabel } from "./authHelpers.ts";

test("formatUsageLabel formats guest, free, and pro quotas cleanly", () => {
  assert.equal(
    formatUsageLabel({ tier: "guest", used_today: 1, daily_limit: 2, remaining: 1 }),
    "1 / 2 free trial readings left today",
  );
  assert.equal(
    formatUsageLabel({ tier: "free", used_today: 2, daily_limit: 5, remaining: 3 }),
    "3 / 5 free readings left today",
  );
  assert.equal(
    formatUsageLabel({ tier: "pro", used_today: 10, daily_limit: 100, remaining: 90 }),
    "Pro · 90 / 100 left today",
  );
});
