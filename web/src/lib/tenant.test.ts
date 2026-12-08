import test from "node:test";
import assert from "node:assert/strict";
import { resolveTenantIdFromParts } from "./tenant.ts";

test("resolveTenantIdFromParts prefers valid query, then storage, then env, else default", () => {
  assert.equal(
    resolveTenantIdFromParts({ queryTenant: "acme", storedTenant: "beta", envTenant: "gamma" }),
    "acme",
  );
  assert.equal(
    resolveTenantIdFromParts({ queryTenant: null, storedTenant: "beta", envTenant: "gamma" }),
    "beta",
  );
  assert.equal(
    resolveTenantIdFromParts({ queryTenant: "../bad", storedTenant: null, envTenant: null }),
    "default",
  );
});
