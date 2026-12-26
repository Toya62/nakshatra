// Frontend state test (Phase 1, S1): the consultation message state must
// retain citations, references, validation and model after onInit/onDone.
// Run with: node --experimental-strip-types src/lib/consultationMessages.test.ts
import test from "node:test";
import assert from "node:assert";
import {
  applyConsultDone,
  applyConsultInit,
  applyConsultNotice,
  applyConsultToken,
  citationLocation,
  citationReferenceNumbers,
  friendlyModelName,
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

test("onNotice stores the AI-unavailable notice and onDone keeps it", () => {
  const afterInits = applyConsultInit(streamed, { model: "gemini", references: [] });
  const notified = applyConsultNotice(afterInits, {
    code: "ai_unavailable",
    message: "The AI service is busy or unavailable. Showing classical references instead. Please retry shortly.",
  });
  assert.equal(notified[1].notice?.code, "ai_unavailable");
  assert.match(notified[1].notice?.message || "", /busy or unavailable/);
  const done = applyConsultDone(notified, { citations: [], model: "fallback" });
  assert.equal(done[1].notice?.code, "ai_unavailable");
  assert.equal(done[1].isStreaming, false);
});

test("kept citations keep their original reference numbers after validation drops one", () => {
  const refs = [
    { work: "BPHS", chapter: "82", verse: "9-16", text: "A" },
    { work: "Lal Kitab", chapter: "12", verse: "2", text: "B" },
    { work: "Phaladeepika", chapter: "11", verse: "5", text: "C" },
    { work: "Vedic Classical Rules", chapter: "1", verse: "10", text: "D" },
  ];
  const message = {
    citations: [
      { work: "BPHS", chapter: "82", verse: "9-16", text: "A" },
      { work: "Phaladeepika", chapter: "11", verse: "5", text: "C" },
      { work: "Vedic Classical Rules (app compilation)", chapter: "1", verse: "10", text: "D" },
    ],
    references: refs,
  };
  assert.deepEqual(citationReferenceNumbers(message), [1, 3, 4]);
});

test("citationLocation omits empty chapter and verse placeholders", () => {
  assert.equal(citationLocation({ work: "X", chapter: "-", verse: "8" }), "v. 8");
  assert.equal(citationLocation({ work: "X", chapter: "11", verse: "5" }), "Ch. 11 · v. 5");
  assert.equal(citationLocation({ work: "X", chapter: "", verse: "1-2" }, true), "श्लोक 1-2");
  assert.equal(citationLocation({ work: "X", chapter: "N/A", verse: "-" }), "");
});

test("friendlyModelName formats provider ids for the answer footer", () => {
  assert.equal(friendlyModelName("gemini/gemini-3.5-flash-lite"), "Gemini 3.5 Flash Lite");
  assert.equal(friendlyModelName("gpt-4o-mini"), "GPT-4o-mini");
  assert.equal(friendlyModelName("fallback"), "");
});

test("onDone keeps streamed text when no cleaned answer is provided", () => {
  const afterTokens = applyConsultToken(streamed, "partial answer");
  const out = applyConsultDone(afterTokens, { citations: [], model: "" });
  assert.equal(out[1].text, "partial answer");
  assert.equal(out[1].citations?.length, 0);
  assert.equal(out[1].isStreaming, false);
});
