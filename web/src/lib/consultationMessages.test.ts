// Frontend state test (Phase 1, S1): the consultation message state must
// retain citations, references, validation and model after onInit/onDone.
// Run with: node --experimental-strip-types src/lib/consultationMessages.test.ts
import test from "node:test";
import assert from "node:assert";
import {
  applyConsultDone,
  applyConsultInit,
  applyConsultToken,
  type ConsultationMessage,
} from "./consultationMessages.ts";

const streamed: ConsultationMessage[] = [
  { role: "user", text: "What does my Saturn period mean for my career?" },
  { role: "assistant", text: "", isStreaming: true },
];

const refs = [
  { work: "Brihat Parashara Hora Shastra", chapter: "24", verse: "10", text: "Saturn dasha.", score: 0.95 },
];

test("onInit stores model and references on the last assistant message", () => {
  const out = applyConsultInit(streamed, { model: "gemini-3.8-flash", references: refs as never });
  assert.equal(out[1].model, "gemini-3.8-flash");
  assert.deepEqual(out[1].references, refs);
  assert.equal(out[0].text, "What does my Saturn period mean for my career?");
  assert.equal(out[1].isStreaming, true);
});

test("onInit is a no-op when the last message is not an assistant message", () => {
  const out = applyConsultInit(
    [{ role: "user", text: "hello" }],
    { model: "m", references: [] }
  );
  assert.deepEqual(out, [{ role: "user", text: "hello" }]);
});

test("onToken appends streamed text to the last assistant message", () => {
  const out = applyConsultToken(applyConsultToken(streamed, "Saturn "), "shapes career.");
  assert.equal(out[1].text, "Saturn shapes career.");
});

test("onDone replaces streamed text with the cleaned answer and keeps citations, validation and model", () => {
  const afterInit = applyConsultInit(streamed, { model: "gemini-3.8-flash", references: refs as never });
  const afterTokens = applyConsultToken(afterInit, "raw streamed text with [99] dropped.");
  const validation = {
    valid: false,
    flags: [{ kind: "citation_out_of_range", message: "Citation [99] is out of range", detail: "" }],
    cleaned_answer: "Saturn Antardasha runs with Mercury Mahadasha.",
    citations_kept: [1],
    citations_dropped: [99],
    claims_checked: 0,
    claims_supported: 0,
    citations_checked: 1,
    citations_supported: 0,
    citation_precision: 0,
    date_placement_match_rate: null,
    dates_removed: [],
  };
  const out = applyConsultDone(afterTokens, {
    citations: [{ work: "Brihat Parashara Hora Shastra", chapter: "24", verse: "10", text: "Saturn dasha." }],
    model: "gemini-3.8-flash",
    validation: validation as never,
    cleaned_answer: "Saturn Antardasha runs with Mercury Mahadasha.",
  });
  assert.equal(out[1].text, "Saturn Antardasha runs with Mercury Mahadasha.");
  assert.equal(out[1].citations?.length, 1);
  assert.equal(out[1].validation?.valid, false);
  assert.deepEqual(out[1].validation?.citations_dropped, [99]);
  assert.deepEqual(out[1].references, refs);
  assert.equal(out[1].model, "gemini-3.8-flash");
  assert.equal(out[1].isStreaming, false);
});

test("onDone keeps streamed text when no cleaned answer is provided", () => {
  const afterTokens = applyConsultToken(streamed, "partial answer");
  const out = applyConsultDone(afterTokens, { citations: [], model: "" });
  assert.equal(out[1].text, "partial answer");
  assert.equal(out[1].citations?.length, 0);
  assert.equal(out[1].isStreaming, false);
});
