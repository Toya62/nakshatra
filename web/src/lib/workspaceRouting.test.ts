import assert from "node:assert/strict";
import test from "node:test";
import { resolveHashToWorkspace, routeToHash } from "./workspaceRouting.ts";

test("maps legacy hashes to the 5 consolidated workspaces", () => {
  assert.deepEqual(resolveHashToWorkspace("#chart"), { workspace: "kundali", subTab: "overview" });
  assert.deepEqual(resolveHashToWorkspace("#panchanga"), { workspace: "today", subTab: "panchanga" });
  assert.deepEqual(resolveHashToWorkspace("#kalsarp"), { workspace: "milan", subTab: "kalsarp" });
  assert.deepEqual(resolveHashToWorkspace("#varshaphal"), { workspace: "kundali", subTab: "varshaphal" });
  assert.deepEqual(resolveHashToWorkspace("#sapana-fal"), { workspace: "consult", subTab: "sapana-fal" });
  assert.deepEqual(resolveHashToWorkspace("#transits"), { workspace: "timing", subTab: "transits" });
  assert.equal(resolveHashToWorkspace("#unknown-tab"), null);
});

test("serializes workspace routes to clean URL hashes", () => {
  assert.equal(routeToHash({ workspace: "kundali", subTab: "overview" }), "kundali");
  assert.equal(routeToHash({ workspace: "kundali", subTab: "varshaphal" }), "varshaphal");
  assert.equal(routeToHash({ workspace: "today", subTab: "patro" }), "today");
  assert.equal(routeToHash({ workspace: "milan", subTab: "doshas" }), "doshas");
});
