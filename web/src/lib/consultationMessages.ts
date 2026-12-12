// Pure message-state transitions for AI consultation streaming (Phase 1, S1).
// Kept free of React so they can be unit-tested with node:test without a DOM:
// the component applies them inside setMessages, the tests assert the state.

import type { RAGAnswer, SearchReference, ValidationResult } from "@/lib/types";

export interface ConsultationMessage {
  role: "user" | "assistant";
  text: string;
  citations?: RAGAnswer["citations"];
  references?: SearchReference[];
  validation?: ValidationResult | null;
  model?: string;
  isStreaming?: boolean;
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
