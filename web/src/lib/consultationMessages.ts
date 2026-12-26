// Pure message-state transitions for AI consultation streaming (Phase 1, S1).
// Kept free of React so they can be unit-tested with node:test without a DOM:
// the component applies them inside setMessages, the tests assert the state.

import type { RAGAnswer, SearchReference, ValidationResult } from "@/lib/types";

export interface ConsultationNotice {
  code?: string;
  message: string;
}

export interface ConsultationMessage {
  role: "user" | "assistant";
  text: string;
  citations?: RAGAnswer["citations"];
  references?: SearchReference[];
  validation?: ValidationResult | null;
  model?: string;
  isStreaming?: boolean;
  notice?: ConsultationNotice;
}

interface CitationLike {
  work: string;
  chapter?: string | null;
  verse?: string | null;
  text?: string;
}

function normalizeWorkName(work: string): string {
  return (work || "").replace(/\s*\(app compilation\)\s*$/i, "").trim().toLowerCase();
}

/**
 * Original reference numbers for the kept citations. Inline markers in the
 * answer use the retrieved reference numbers (for example [3], [4]); when
 * validation drops a citation, the sources list must keep those numbers
 * instead of renumbering from 1.
 */
export function citationReferenceNumbers(message: {
  citations?: CitationLike[];
  references?: CitationLike[];
}): number[] {
  const citations = message.citations || [];
  const refs = message.references || [];
  return citations.map((citation, index) => {
    const id = normalizeWorkName(citation.work);
    const ch = (citation.chapter || "").trim();
    const vs = (citation.verse || "").trim();
    const exact = refs.findIndex(
      (ref) =>
        normalizeWorkName(ref.work) === id &&
        (ref.chapter || "").trim() === ch &&
        (ref.verse || "").trim() === vs &&
        (citation.text === undefined || ref.text === citation.text)
    );
    if (exact >= 0) return exact + 1;
    const loose = refs.findIndex(
      (ref) =>
        normalizeWorkName(ref.work) === id &&
        (ref.chapter || "").trim() === ch &&
        (ref.verse || "").trim() === vs
    );
    return loose >= 0 ? loose + 1 : index + 1;
  });
}

/** Readable location line for a citation; never prints placeholders like "Ch. -". */
export function citationLocation(citation: CitationLike, isNe: boolean = false): string {
  const chapter = (citation.chapter || "").trim();
  const verse = (citation.verse || "").trim();
  const parts: string[] = [];
  if (chapter && chapter !== "-" && chapter.toUpperCase() !== "N/A") {
    parts.push(isNe ? `अध्याय ${chapter}` : `Ch. ${chapter}`);
  }
  if (verse && verse !== "-" && verse.toUpperCase() !== "N/A") {
    parts.push(isNe ? `श्लोक ${verse}` : `v. ${verse}`);
  }
  return parts.join(" · ");
}

/** Friendly model label for the answer footer (raw ids stay in the tooltip). */
export function friendlyModelName(model: string | null | undefined): string {
  const raw = (model || "").trim();
  if (!raw || raw === "fallback") return "";
  const base = raw.includes("/") ? raw.split("/").pop() || raw : raw;
  if (/^gpt-/i.test(base)) return "GPT-" + base.slice(4);
  return base
    .split("-")
    .filter(Boolean)
    .map((part) => part.toLowerCase().charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}

function updateLastAssistant(
  messages: ConsultationMessage[],
  patch: Partial<ConsultationMessage>
): ConsultationMessage[] {
  const updated = [...messages];
  const last = updated[updated.length - 1];
  if (last && last.role === "assistant") {
    updated[updated.length - 1] = { ...last, ...patch };
  }
  return updated;
}

export function applyConsultInit(
  messages: ConsultationMessage[],
  initData: { model: string; references: SearchReference[] }
): ConsultationMessage[] {
  return updateLastAssistant(messages, {
    model: initData.model,
    references: initData.references,
  });
}

export function applyConsultNotice(
  messages: ConsultationMessage[],
  notice: ConsultationNotice
): ConsultationMessage[] {
  return updateLastAssistant(messages, { notice });
}

export function applyConsultToken(
  messages: ConsultationMessage[],
  token: string
): ConsultationMessage[] {
  const updated = [...messages];
  const last = updated[updated.length - 1];
  if (last && last.role === "assistant") {
    updated[updated.length - 1] = { ...last, text: last.text + token };
  }
  return updated;
}

export function applyConsultDone(
  messages: ConsultationMessage[],
  doneData: {
    citations: RAGAnswer["citations"];
    model: string;
    validation?: ValidationResult | null;
    cleaned_answer?: string;
  }
): ConsultationMessage[] {
  const updated = [...messages];
  const last = updated[updated.length - 1];
  if (last && last.role === "assistant") {
    updated[updated.length - 1] = {
      ...last,
      text:
        doneData.cleaned_answer && doneData.cleaned_answer.trim().length > 0
          ? doneData.cleaned_answer
          : last.text,
      citations: doneData.citations,
      validation: doneData.validation ?? null,
      model: doneData.model || last.model,
      isStreaming: false,
    };
  }
  return updated;
}
