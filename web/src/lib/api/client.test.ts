import test from "node:test";
import assert from "node:assert/strict";
import { formatFetchError } from "./client.ts";

test("formatFetchError turns TimeoutError into clear retry message", () => {
  const err = new Error("signal timed out");
  err.name = "TimeoutError";
  assert.match(formatFetchError(err, "Panchanga"), /Panchanga.*timed out.*try again/i);
});

test("formatFetchError preserves regular Error messages", () => {
  assert.equal(formatFetchError(new Error("Backend 502"), "Yogas"), "Backend 502");
});
