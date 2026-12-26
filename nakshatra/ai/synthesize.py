"""
Nakshatra Synthesis - LLM answer generation over retrieved context.

- build_prompt: assembles the consultation prompt with numbered
  classical references and optional birth chart context
- extract_citations: parses [n] citation markers from model output
- LLMSynthesizer: generates answers via OpenAI-compatible or Google
  GenAI APIs (optional [ai] extra, lazily imported)
- FallbackSynthesizer: deterministic synthesis that formats the
  retrieved references verbatim (no API key required)
"""

from __future__ import annotations

import json
import logging
import os
import re
import threading
import time
from abc import ABC, abstractmethod
from collections.abc import Iterator
from typing import Any, Literal

from pydantic import BaseModel, Field

from nakshatra.ai.chart_context import (
    clean_node_name,
    clean_node_names,
    enum_value,
)
from nakshatra.ai.chart_context import (
    compact_birth_context as _compact_birth_context,
)
from nakshatra.ai.chart_context import (
    format_chart_contract as _format_birth_summary,
)
from nakshatra.ai.openui import (
    UiMode,
    build_openui_fallback,
    extract_openui_text,
    strip_bad_sentences_from_openui,
    strip_dropped_citations_from_openui,
    strip_openui_fences,
)
from nakshatra.ai.prompts import (  # noqa: F401
    SYSTEM_PROMPT,
    SYSTEM_PROMPT_CAREER,
    SYSTEM_PROMPT_CONCEPTUAL,
    SYSTEM_PROMPT_HEALTH,
    SYSTEM_PROMPT_NATAL,
    SYSTEM_PROMPT_NE,
    SYSTEM_PROMPT_NE_CAREER,
    SYSTEM_PROMPT_NE_CONCEPTUAL,
    SYSTEM_PROMPT_NE_HEALTH,
    SYSTEM_PROMPT_NE_NATAL,
    SYSTEM_PROMPT_NE_PREDICTION,
    SYSTEM_PROMPT_NE_RELATIONSHIP,
    SYSTEM_PROMPT_NE_REMEDIAL,
    SYSTEM_PROMPT_PREDICTION,
    SYSTEM_PROMPT_RELATIONSHIP,
    SYSTEM_PROMPT_REMEDIAL,
    ConsultationIntent,
    classify_intent,
    get_system_prompt,
)
from nakshatra.ai.retrieval import SearchResult
from nakshatra.ai.validate import (
    ValidationFlag,
    ValidationResult,
    failed_claim_sentence_keys,
    sentence_key,
    validate_answer,
)

logger = logging.getLogger(__name__)

# User-facing, non-fatal notice shown when every configured AI provider failed
# and the answer fell back to the deterministic classical-reference list.
AI_UNAVAILABLE_NOTICE = (
    "The AI service is busy or unavailable. Showing classical references instead. "
    "Please retry shortly."
)

_ROUTER_STATE_LOCK = threading.Lock()
_MODEL_COOLDOWN_UNTIL: dict[str, float] = {}
_DISCOVERED_MODELS_CACHE: dict[str, tuple[float, list[str]]] = {}
_NON_CHAT_MODEL_TOKENS = ("embed", "whisper", "tts", "dall-e", "imagen", "moderation", "audio")


def _model_cooldown_sec() -> float:
    try:
        return max(0.0, float(os.environ.get("AI_MODEL_COOLDOWN_SEC", "60")))
    except ValueError:
        return 60.0


def _candidate_timeout_sec() -> float:
    try:
        return max(2.0, float(os.environ.get("AI_CANDIDATE_TIMEOUT_SEC", "10")))
    except ValueError:
        return 10.0


def _request_budget_sec() -> float:
    try:
        return max(5.0, float(os.environ.get("AI_REQUEST_BUDGET_SEC", "25")))
    except ValueError:
        return 25.0


def _mark_model_cooldown(base_url: str, model: str) -> None:
    sec = _model_cooldown_sec()
    if sec <= 0:
        return
    key = f"{base_url}|{model}"
    with _ROUTER_STATE_LOCK:
        _MODEL_COOLDOWN_UNTIL[key] = time.monotonic() + sec


def _filter_cooldown_candidates(base_url: str, candidates: list[str]) -> list[str]:
    now = time.monotonic()
    with _ROUTER_STATE_LOCK:
        active = [
            m for m in candidates
            if _MODEL_COOLDOWN_UNTIL.get(f"{base_url}|{m}", 0.0) <= now
        ]
        if active:
            return active
        # All candidates cooled down: reset their cooldowns so we still attempt recovery.
        for m in candidates:
            _MODEL_COOLDOWN_UNTIL.pop(f"{base_url}|{m}", None)
    return list(candidates)


def _model_priority_key(model_id: str) -> tuple[int, str]:
    low = model_id.lower()
    if "combo" in low:
        return (0, low)
    if low.startswith("ag/") or "gemini" in low:
        return (1, low)
    if any(low.startswith(p) for p in ("groq/", "iflow/", "qwen/", "deepseek/", "openrouter/")):
        return (2, low)
    return (3, low)


# Task 13 step 8: the only supported consultation languages. The API
# rejects anything else (400); get_system_prompt() accepts the legacy
# "nepali"/"nep" aliases for back-compat but raises ValueError on any
# other value instead of silently falling back to English.
SupportedLanguage = Literal["en", "ne"]

# Task 13 step 5: decoding controls shared by the OpenAI-compatible and
# Google GenAI paths. OpenAI calls use temperature 0.35 and max_tokens from
# MAX_OUTPUT_TOKENS (default 4096); the Google calls use the same values via
# types.GenerateContentConfig. The Google API has no frequency/presence
# penalty parameters, so none are set here.
GOOGLE_TEMPERATURE = 0.2
GOOGLE_PRIMARY_MODEL = "gemini-3.8-flash"
# Google rotation list: primary first, then the flash-preview fallback
# already used as a router fallback ("gemini/gemini-3-flash-preview" in the
# OpenAI-compatible paths), with the "gemini/" router prefix stripped for
# the direct Google GenAI API. Provider priority order is unchanged.
GOOGLE_ROTATION_MODELS = (GOOGLE_PRIMARY_MODEL, "gemini-3-flash-preview")


def _google_generation_config() -> Any:
    """Build the Google GenAI generation config (Task 13 step 5).

    Mirrors the OpenAI decoding controls: temperature 0.35 and
    max_output_tokens from MAX_OUTPUT_TOKENS (default 4096). Requires the
    google-genai package; raises ImportError if it is not installed rather
    than silently sending an uncontrolled call.
    """
    from google.genai import types  # type: ignore[import-not-found,import-untyped]

    max_tokens = int(os.environ.get("MAX_OUTPUT_TOKENS", "4096"))
    return types.GenerateContentConfig(
        temperature=GOOGLE_TEMPERATURE,
        max_output_tokens=max_tokens,
    )


class Citation(BaseModel):
    """A classical reference cited in an answer."""

    work: str
    chapter: str = ""
    verse: str = ""
    text: str


class Answer(BaseModel):
    """A synthesized consultation answer."""

    question: str
    answer: str
    citations: list[Citation] = Field(default_factory=list)
    model: str = ""
    # Post-generation validation (Task 13 step 1): flags for chart claims
    # that do not match the chart context and for dropped citations.
    # None for answers that were not LLM-validated (e.g. fallback).
    validation: ValidationResult | None = None
    # Why the deterministic classical-reference fallback was used instead of an
    # LLM answer (provider error such as 429/503/invalid key). None when an LLM
    # produced the answer or no provider was configured.
    fallback_reason: str | None = None


class BaseSynthesizer(ABC):
    """Interface for answer synthesizers.

    Fallback visibility contract (read by the API layer after each call):

    - ``last_notice``: user-facing notice when the last call fell back because
      an AI provider failed, else ``None``. Use ``pop_fallback_notice()`` to
      read and clear it.
    - ``last_fallback_reason``: diagnostic reason for the fallback (provider
      label + error), else ``None``.
    - ``fallback_used``: ``True`` when the last call returned fallback output
      because the AI provider failed.
    """

    last_notice: str | None = None
    last_fallback_reason: str | None = None
    fallback_used: bool = False

    def pop_fallback_notice(self) -> str | None:
        """Return and clear the notice for the last AI-provider fallback."""
        notice = getattr(self, "last_notice", None)
        self.last_notice = None
        return notice

    @abstractmethod
    def synthesize(
        self,
        question: str,
        results: list[SearchResult],
        birth_context: dict[str, Any] | None = None,
        language: SupportedLanguage = "en",
        ui_mode: UiMode = "markdown",
        chat_history: list[dict] | None = None,
    ) -> Answer:
        """Generate an answer from retrieved search results."""

    def synthesize_stream(
        self,
        question: str,
        results: list[SearchResult],
        birth_context: dict[str, Any] | None = None,
        language: SupportedLanguage = "en",
        ui_mode: UiMode = "markdown",
        chat_history: list[dict] | None = None,
    ) -> Iterator[str]:
        """Stream answer tokens. Defaults to yielding complete synthesized text."""
        if ui_mode != "markdown":
            ans = self.synthesize(
                question, results, birth_context, language=language, ui_mode=ui_mode, chat_history=chat_history  # type: ignore[call-arg]
            )
        else:
            ans = self.synthesize(question, results, birth_context, language=language, chat_history=chat_history)
        yield ans.answer


# Works that are app compilations, not scripture translations. They must
# not be presented to the model (or the seeker) as classical verses.
_REFERENCE_DISPLAY_NAMES = {
    "Vedic Classical Rules": "Vedic Classical Rules (app compilation)",
}
_COMPILATION_WORKS = {"Vedic Classical Rules"}


def _citation_label(index: int, result: SearchResult) -> str:
    """Format '[n] Work, Chapter X, Verse Y' for the prompt."""
    chunk = result.chunk
    parts = [_REFERENCE_DISPLAY_NAMES.get(chunk.work, chunk.work)]
    if chunk.work in _COMPILATION_WORKS:
        if chunk.chapter or chunk.verse:
            parts.append(f"Rule {chunk.chapter or '?'}.{chunk.verse or '?'}")
    else:
        if chunk.chapter:
            parts.append(f"Chapter {chunk.chapter}")
        if chunk.verse:
            parts.append(f"Verse {chunk.verse}")
    return f"[{index}] {' '.join(parts)}"


# Task 13 step 7: prompt token budget. The budget counts the whole
# assembled prompt; when it is exceeded, the raw compact chart JSON is
# shortened first (the formatted summary already carries the facts),
# the summary is never cut, and references are never silently dropped.
# Overridable with the PROMPT_TOKEN_BUDGET environment variable.
PROMPT_TOKEN_BUDGET = 16000
PROMPT_BUDGET_NOTE = (
    "[Note: the raw birth chart JSON below was shortened to fit the "
    "prompt token budget; the formatted summary below carries the full "
    "facts. Do not treat the shortened JSON as the complete chart.]"
)


def _prompt_token_budget() -> int:
    """Effective prompt token budget (env override, default 16000)."""
    try:
        return int(os.environ.get("PROMPT_TOKEN_BUDGET", str(PROMPT_TOKEN_BUDGET)))
    except ValueError:
        return PROMPT_TOKEN_BUDGET


def estimate_prompt_tokens(text: str) -> int:
    """Rough prompt-token estimate: ~4 characters per token.

    tiktoken is not installed, so this is the standard rough heuristic
    for English text: a soft budget that prevents gross context
    overflow, not an exact tokenizer count. (Devanagari text tokenizes
    denser than 4 chars/token, so the estimate is optimistic for
    Nepali prompts; the budget still bounds the worst case.)
    """
    return (len(text) + 3) // 4


def _apply_prompt_token_budget(prompt: str) -> str:
    """Shorten the raw compact chart JSON until the prompt fits the budget.

    Drops the largest top-level keys of the ``Birth chart context:``
    JSON first, then the whole JSON if still over budget, and signals
    the shortening in the prompt itself (note line + ``"__truncated__"``
    marker in the JSON). The formatted summary and the numbered
    references are left untouched. Prompts without a birth chart
    context, and prompts already within budget, are returned as-is.
    """
    budget = _prompt_token_budget()
    if estimate_prompt_tokens(prompt) <= budget:
        return prompt
    lines = prompt.split("\n")
    for index, line in enumerate(lines):
        if not line.startswith("Birth chart context: "):
            continue
        try:
            ctx = json.loads(line[len("Birth chart context: ") :])
        except json.JSONDecodeError:
            break
        if not isinstance(ctx, dict):
            break
        while ctx and estimate_prompt_tokens("\n".join(lines)) > budget:
            largest = max(ctx, key=lambda key: len(json.dumps(ctx[key], default=str)))
            del ctx[largest]
            lines[index] = "Birth chart context: " + json.dumps(ctx)
        ctx["__truncated__"] = True
        lines[index] = "Birth chart context: " + json.dumps(ctx)
        lines.insert(index, PROMPT_BUDGET_NOTE)
        break
    return "\n".join(lines)


_DOMAIN_VARGAS: dict[str, tuple[str, ...]] = {
    # Legacy domain names
    "career": ("D1", "D10"),
    "marriage": ("D1", "D9"),
    "relationship": ("D1", "D9"),
    "health": ("D1", "D6", "D30"),
    "wealth": ("D1", "D2", "D11"),
    "abroad": ("D1", "D4"),
    "education": ("D1", "D24"),
    "children": ("D1", "D7"),
    # ConsultationIntent values (build_prompt passes intent.value)
    "career_finance": ("D1", "D10"),
    "health_wellness": ("D1", "D6", "D30"),
    "natal_identity": ("D1", "D9"),
    "event_prediction": ("D1", "D9", "D10"),
    "remedial": ("D1", "D9"),
    "conceptual": ("D1", "D9"),
}

# ConsultationIntent value -> deterministic prediction domain key.
_INTENT_PREDICTION_DOMAIN: dict[str, str] = {
    "career_finance": "career",
    "relationship": "relationship",
    "health_wellness": "health",
}


def build_chart_facts(
    birth_context: dict[str, Any],
    domain: str = "general",
    today: str | None = None,
) -> dict[str, Any]:
    """Build a compact, pre-computed CHART_FACTS dict (~800-1200 tokens) for grounded synthesis."""
    from datetime import date as _date

    today_str = today or _date.today().isoformat()
    asc_raw = birth_context.get("ascendant")
    asc = asc_raw if isinstance(asc_raw, dict) else {}
    asc_deg = asc.get("degree_in_sign")
    asc_sign = asc.get("sign") or (str(asc_raw) if isinstance(asc_raw, str) and asc_raw else "?")
    cusp_warning = None
    if isinstance(asc_deg, (int, float)) and (asc_deg < 1.5 or asc_deg > 28.5):
        cusp_warning = f"WARNING: Ascendant at {asc_deg:.2f} deg is within 1.5 deg of sign cusp"

    # Active timing across Vimshottari, Yogini, Tribhagi
    dashas = birth_context.get("dashas") or {}
    active_timing: dict[str, Any] = {"date": today_str}
    for sys_key, sys_obj in (
        ("vimshottari", dashas),
        ("yogini", ((dashas.get("extended") or {}).get("yogini")) if isinstance(dashas.get("extended"), dict) else None),
        ("tribhagi_balanced", ((dashas.get("extended") or {}).get("tribhagi_balanced")) if isinstance(dashas.get("extended"), dict) else None),
    ):
        if isinstance(sys_obj, dict) and (sys_obj.get("current_md") or sys_obj.get("current_ad")):
            md = sys_obj.get("current_md") or {}
            ad = sys_obj.get("current_ad") or {}
            pd = sys_obj.get("current_pd") or {}
            active_timing[sys_key] = (
                f"{clean_node_name(md.get('lord'))} MD / {clean_node_name(ad.get('lord'))} AD / "
                f"{clean_node_name(pd.get('lord'))} PD (PD ends {str(pd.get('end', '?'))[:10]})"
            )

    # Domain prediction tier from the deterministic engine, when available.
    # The earlier crude friction counter could contradict the evaluated
    # domain predictions (e.g. MIXED here while every domain said Favorable),
    # so it was removed rather than giving the model two timing verdicts.
    pred_domain = _INTENT_PREDICTION_DOMAIN.get((domain or "").lower().strip())
    predictions = birth_context.get("predictions")
    if pred_domain and isinstance(predictions, dict):
        pred = predictions.get(pred_domain)
        if isinstance(pred, dict) and pred.get("promise_tier"):
            active_timing["domain_prediction_tier"] = enum_value(pred.get("promise_tier"))

    # Domain-sliced Vargas
    dom_key = (domain or "general").lower().strip()
    allowed_vargas = _DOMAIN_VARGAS.get(dom_key, ("D1", "D9", "D10"))
    raw_vargas = birth_context.get("vargas") or {}
    varga_slice = {k: raw_vargas[k] for k in allowed_vargas if k in raw_vargas}

    # Missing blocks disclosure (blocks the summary/JSON can actually carry;
    # "doshas" was never attached and produced a permanent false warning).
    missing_blocks = [
        k for k in ("ashtakavarga", "transits", "kp", "yogas") if not birth_context.get(k)
    ]

    return clean_node_names({
        "question_domain": dom_key,
        "lagna": f"{asc_sign} {asc_deg:.2f} deg" if isinstance(asc_deg, (int, float)) else asc_sign,
        **({"cusp_warning": cusp_warning} if cusp_warning else {}),
        "active_timing": active_timing,
        "vargas": varga_slice,
        "missing_blocks": missing_blocks,
    })


def build_prompt(
    question: str,
    results: list[SearchResult],
    birth_context: dict[str, Any] | None = None,
    language: str = "en",
    intent: ConsultationIntent | str | None = None,
    chat_history: list[dict] | None = None,
) -> str:
    """Assemble the consultation prompt with classical references and natal context."""
    if intent is None:
        intent = classify_intent(question)
    elif not isinstance(intent, ConsultationIntent):
        try:
            intent = ConsultationIntent(str(intent).lower().strip())
        except ValueError:
            intent = classify_intent(question)

    is_ne = (language or "").lower().strip() in ("ne", "nepali", "nep")
    lines: list[str] = []
    if results:
        lines.append("References (retrieved sources; cite using [1], [2] markers only for the reference numbers below, in order, and only for claims the source supports; do not invent citation numbers):")
        for index, result in enumerate(results, start=1):
            lines.append(f"{_citation_label(index, result)}: {result.chunk.text}")
        lines.append("")
    if birth_context:
        ayanamsa = enum_value(birth_context.get("ayanamsa", "jhora_lahiri"))
        zodiac = enum_value(birth_context.get("zodiac", "sidereal"))
        house_sys = enum_value(birth_context.get("house_system", "WholeSign"))
        lines.append(
            f"[Lineage: {str(zodiac).capitalize()} Zodiac | Ayanamsa: {ayanamsa} | "
            f"Houses: {house_sys} | Engine: Swiss Ephemeris]"
        )
        compact_ctx = _compact_birth_context(birth_context)
        chart_facts = build_chart_facts(birth_context, domain=intent.value)
        lines.append(f"CHART_FACTS (PRE-COMPUTED, DO NOT RECALCULATE): {json.dumps(chart_facts, ensure_ascii=False)}")
        lines.append(f"Birth chart context: {json.dumps(compact_ctx)}")
        # Muhurtha lines only for timing questions (Event Prediction intent):
        # they describe the query moment, not the birth moment.
        summary = _format_birth_summary(
            birth_context,
            include_muhurtha=(intent == ConsultationIntent.EVENT_PREDICTION),
        )
        if summary:
            lines.append("\n" + summary)
        # Task 13 step 8: the server used to swallow transits/predictions/
        # remedies failures (bare `except: pass` in _attach_chart_derived_
        # context) while telling the model the chart is complete ground
        # truth. When any part failed, the missing part is recorded in
        # birth_context["partial_context"]: surface it here so the model
        # knows the context is partial and must not invent the missing data.
        partial = birth_context.get("partial_context")
        if isinstance(partial, list) and partial:
            missing = ", ".join(str(part) for part in partial)
            lines.append(
                "PARTIAL CONTEXT WARNING: the birth chart context above is "
                f"INCOMPLETE: the following could not be calculated: {missing}. "
                "Treat the chart as partial ground truth only. Do NOT invent, "
                "guess, or fill in the missing parts from general knowledge; "
                "answer only from what is actually provided, and say plainly "
                "which part of the answer the missing data prevents you from giving."
            )
        dashas_dict = birth_context.get("dashas") if isinstance(birth_context, dict) else None
        if isinstance(dashas_dict, dict):
            cur_md = dashas_dict.get("current_md") or {}
            cur_ad = dashas_dict.get("current_ad") or {}
            if cur_md.get("lord") or cur_ad.get("lord"):
                lines.append(
                    "CURRENT RUNNING PERIOD (LEAD WITH THIS): "
                    f"Mahadasha={clean_node_name(cur_md.get('lord'))} "
                    f"({cur_md.get('start', '')} to {cur_md.get('end', '')}), "
                    f"Antardasha={clean_node_name(cur_ad.get('lord'))} "
                    f"({cur_ad.get('start', '')} to {cur_ad.get('end', '')}). "
                    "Begin your answer by centering on this running Mahadasha and Antardasha "
                    "and current transits before general natal placements."
                )
        lines.append("")
        lines.append(
            "CRITICAL DIRECTIVE: The seeker's birth chart, planetary placements, and exact Dasha date ranges "
            "are ALREADY PROVIDED above. DO NOT claim that birth details are missing or ask the seeker for their birth data. "
            "Directly answer their specific question using the running period, house lords, active transits, and exact dasha date ranges, without generic filler."
        )
    else:
        lines.append(
            "[Note: No birth chart context provided for this query. Answer using classical Jyotish principles directly. "
            "Explain the interpretive framework clearly, and guide the seeker to provide their exact birth date, "
            "time, and location to calculate personalized date ranges down to specific months and weeks.]\n"
        )

    # Include conversation history for multi-turn context (bounded so history never crowds out chart contract)
    if chat_history:
        max_history_chars = 3200
        selected_lines: list[str] = []
        used_chars = 0
        for msg in reversed(chat_history[-20:]):
            role = msg.get("role", "user") if isinstance(msg, dict) else getattr(msg, "role", "user")
            content = str(msg.get("content", "") if isinstance(msg, dict) else getattr(msg, "content", ""))
            prefix = "Seeker: " if role == "user" else "Jyotishi: "
            entry = prefix + content[:800]
            if used_chars + len(entry) > max_history_chars and selected_lines:
                break
            selected_lines.append(entry)
            used_chars += len(entry)
        if selected_lines:
            lines.append("\nConversation History (most recent last):")
            lines.extend(reversed(selected_lines))
            lines.append("")

    lines.append(f"Question: {question}")

    if intent == ConsultationIntent.NATAL_IDENTITY:
        if is_ne:
            lines.append(
                "आत्म-स्वरूप तथा कुण्डली परिचय निर्देशन:\n"
                "कुनै औपचारिक भूमिका नराखी एक अनुभवी ज्योतिषाचार्य जस्तै सरल र गहिरो नेपालीमा "
                "कुण्डलीको लग्न र लग्नेश (व्यक्तित्व र वात/पित्त/कफ प्रकृति), चन्द्र र नक्षत्र "
                "(भावनात्मक बनोट), सूर्य र आत्मकारक (जीवनको मूल उद्देश्य), तथा सक्रिय योग र "
                "स्वभावगत सबल पक्षहरू बुझाउनुहोस्। नसोधिएसम्म जागिरको मिति वा उपाय नथोपर्नुहोस्, "
                "र [१], [२] वा सन्दर्भ सूची नराख्नुहोस्।"
            )
        else:
            lines.append(
                "NATAL IDENTITY CONSULTATION GUIDANCE:\n"
                "Speak like a real, seasoned Jyotishi sitting across from the seeker: no greetings, "
                "no rigid template headers. Cite retrieved classical verses with [1], [2] markers only "
                "for the reference numbers provided. "
                "Weave their Lagna and Lagna lord (outer nature & Prakriti), Moon sign/Nakshatra/Pada "
                "(emotional wiring), Sun & Atmakaraka (core life purpose), and active yogas into warm, "
                "insightful prose connected to real human experience. Do not invent job windows or "
                "unsolicited remedies."
            )
    elif intent == ConsultationIntent.REMEDIAL:
        if is_ne:
            lines.append(
                "व्यावहारिक उपाय निर्देशन:\n"
                "अनुभवी ज्योतिषाचार्य जस्तै सरल नेपालीमा मुख्य ग्रह पीडा (कुन ग्रह, कुन भाव र कारण) "
                "स्पष्ट पार्नुहोस्, र त्यसपछि सूर्योदयदेखि सूर्यास्तसम्म मात्र गरिने ४३ दिने मुख्य "
                "दिउँसो उपाय, जीव सेवा (गाई/कुकुर/चरा/माछा) वा घरेलु नियम, र कडा सावधानी (निषेध) "
                "सहज रूपमा दिनुहोस्। [१], [२] वा सन्दर्भ सूची नराख्नुहोस्।"
            )
        else:
            lines.append(
                "REMEDIAL CONSULTATION GUIDANCE:\n"
                "Speak like a real, compassionate Jyotishi. Cite retrieved classical verses with [1], [2] "
                "markers only for the reference numbers provided. "
                "Name the exact strained planet/house and why it is afflicted, then lay out a clear, "
                "daytime-only (sunrise to sunset) 43-day primary upaya, practical creature/household seva, "
                "and specific behavioral savdhani (what to avoid)."
            )
    elif intent == ConsultationIntent.CAREER_FINANCE:
        if is_ne:
            lines.append(
                "पेशा तथा आर्थिक परामर्श निर्देशन:\n"
                "दशम भाव, दशमेश, अमात्यकारक र D10 दशमांशबाट कार्यक्षेत्रको स्वाभाविक क्षमता "
                "बताउनुहोस्, अनि सक्रिय महादशा/अन्तर्दशा, गोचर र SAV बललाई हालको परिस्थिति र "
                "एडी (YYYY-MM-DD) समय अवधिसँग जोड्नुहोस् (सन्दर्भमा बि.सं. दिइएको छ भने त्यो पनि लेख्नुहोस्, आफैँ परिवर्तन नगर्नुहोस्)। [१], [२] वा सन्दर्भ सूची नराख्नुहोस्।"
            )
        else:
            lines.append(
                "CAREER & FINANCE CONSULTATION GUIDANCE:\n"
                "Speak like a real vocational Jyotishi. Cite retrieved classical verses with [1], [2] "
                "markers only for the reference numbers provided. "
                "Connect the 10th house, 10th lord, Amatyakaraka, D10, active Mahadasha/Antardasha, "
                "Jupiter/Saturn transits, and SAV strength to their actual career trajectory, with concrete "
                "preparation, momentum, and caution windows in AD (YYYY-MM-DD); use a BS date only "
                "when the chart context supplies one, and never convert dates yourself."
            )
    elif intent == ConsultationIntent.RELATIONSHIP:
        if is_ne:
            lines.append(
                "वैवाहिक तथा सम्बन्ध परामर्श निर्देशन:\n"
                "सप्तम भाव, सप्तमेश, शुक्र/बृहस्पति, दाराकारक, चन्द्र-चन्द्र तालमेल र D9 नवांशबाट "
                "साझेदारीको स्वभाव र समय अवधि (YYYY-MM-DD; सन्दर्भमा बि.सं. छ भने मात्र) सरल, मर्यादित नेपालीमा बुझाउनुहोस्। "
                "विच्छेद वा निश्चित विवाह मिति भविष्यवाणी नगर्नुहोस् र [१], [२] वा सन्दर्भ सूची नराख्नुहोस्।"
            )
        else:
            lines.append(
                "RELATIONSHIP & MARRIAGE CONSULTATION GUIDANCE:\n"
                "Speak like a wise, empathetic Jyotishi. Cite retrieved classical verses with [1], [2] "
                "markers only for the reference numbers provided. "
                "Synthesize the 7th house, 7th lord, Venus/Jupiter, Darakaraka, Moon temperament, and D9 "
                "Navamsha with active dasha/transit windows in AD (YYYY-MM-DD); use a BS date only "
                "when the context supplies one. Never predict divorce or fixed marriage dates."
            )
    elif intent == ConsultationIntent.HEALTH_WELLNESS:
        if is_ne:
            lines.append(
                "स्वास्थ्य तथा कल्याण परामर्श निर्देशन:\n"
                "लग्न बल, सूर्यको ऊर्जा, वात/पित्त/कफ प्रकृति, १औं/६औं/८औं/१२औं भाव र सक्रिय दशा-गोचरबाट "
                "संवेदनशील समय (YYYY-MM-DD; सन्दर्भमा बि.सं. छ भने मात्र) र दिउँसो मात्र गरिने ४३ दिने स्वास्थ्य दिनचर्या "
                "भयमुक्त भाषामा बुझाउनुहोस्। ज्योतिष चिकित्सा निदान होइन, चिकित्सकको सल्लाह लिन स्पष्ट "
                "भन्नुहोस्। [१], [२] वा सन्दर्भ सूची नराख्नुहोस्।"
            )
        else:
            lines.append(
                "HEALTH & WELLNESS CONSULTATION GUIDANCE:\n"
                "Speak like a protective, grounded Medical Jyotishi: never use career wording, and cite "
                "retrieved classical verses with [1], [2] markers only for the reference numbers provided. "
                "Ground vitality and Prakriti (Vata/Pitta/Kapha) in "
                "1st/6th/8th/12th houses, active dashas, and transits with AD wellness windows (BS only "
                "when the context supplies it) and a daytime-only 43-day regimen. Clearly state "
                "astrology is not medical diagnosis."
            )
    elif intent == ConsultationIntent.CONCEPTUAL:
        if is_ne:
            lines.append(
                "शास्त्रीय अवधारणा निर्देशन:\n"
                "एक अनुभवी गुरुले शिष्यलाई बुझाएझैं शास्त्रीय अर्थ, ग्रह-भावको संयोजन, भङ्ग हुने नियम "
                "र वास्तविक जीवनमा देखिने प्रभाव सरल नेपालीमा बुझाउनुहोस्। [१], [२] वा सन्दर्भ सूची नराख्नुहोस्।"
            )
        else:
            lines.append(
                "CONCEPTUAL JYOTISH GUIDANCE:\n"
                "Teach clearly like a master Jyotishi. Cite retrieved classical verses with [1], [2] "
                "markers only for the reference numbers provided. "
                "Explain the classical meaning, how it forms and cancels (bhanga), and how it shows up "
                "in real human life."
            )
    else:
        if is_ne:
            lines.append(
                "\nभाषा निर्देशन: सोधकर्ताको भाषा नेपाली भएकाले सम्पूर्ण परामर्श शुद्ध, स्वाभाविक र सरल "
                "नेपालीमा एक अनुभवी ज्योतिषाचार्य जस्तै दिनुहोस्। सक्रिय महादशा, अन्तर्दशा, ग्रह स्थिति र "
                "गोचरका आधारमा यकिन समय (YYYY-MM-DD; सन्दर्भमा बि.सं. छ भने मात्र) र आवश्यक दिउँसो-मात्र उपाय सहज अनुच्छेदमा "
                "बताउनुहोस्। [१], [२] जस्ता सन्दर्भ अङ्क वा सन्दर्भ सूची कहिल्यै नराख्नुहोस्।"
            )
        else:
            lines.append(
                "CONSULTATION STYLE GUIDANCE:\n"
                "Answer directly like a seasoned Vedic astrologer in natural, flowing prose: no greetings, "
                "no rigid template boilerplate. Cite retrieved classical verses with [1], [2] markers only "
                "for the reference numbers provided, and do not state uncited classical claims as fact. "
                "Center your reading on the exact planetary placements, house lordships, active Mahadasha / "
                "Antardasha / Pratyantardasha dates in AD (YYYY-MM-DD; BS only when the context supplies "
                "it; never convert dates yourself), and transits from the chart context above, translating "
                "technical terms into plain human insight."
            )
    return _apply_prompt_token_budget("\n".join(lines))


def extract_citations(answer: str, results: list[SearchResult]) -> list[Citation]:
    """Parse [n] markers from model output into citations."""
    used = sorted({int(match) for match in re.findall(r"\[(\d+)\]", answer)})
    citations: list[Citation] = []
    for number in used:
        if 1 <= number <= len(results):
            chunk = results[number - 1].chunk
            citations.append(
                Citation(
                    work=_REFERENCE_DISPLAY_NAMES.get(chunk.work, chunk.work),
                    chapter=chunk.chapter,
                    verse=chunk.verse,
                    text=chunk.text,
                )
            )
    return citations


def _clean_repeated_phrases(text: str) -> str:
    """Detect and truncate degenerative LLM repetition loops (e.g. phrase repeated 3+ times)."""
    pattern = re.compile(r"([^\n\r]{3,40}?)(?:\s*[:\-–]?\s*\1){2,}", re.IGNORECASE)
    return pattern.sub(r"\1", text)


def _resolve_citations(
    answer: str,
    results: list[SearchResult],
    dropped: list[int] | None = None,
    *,
    fallback_all: bool = False,
) -> list[Citation]:
    """Return explicit [n] citations from an answer.

    When the model emitted no [n] markers, citations stay empty unless
    ``fallback_all`` is set (the deterministic fallback answer is a
    reference list, so listing every retrieved reference there is honest).
    Earlier every no-marker LLM answer listed all retrieved chunks as
    citations, even though the answer never cited them.
    """
    citations = extract_citations(answer, results)
    if citations or not results or not fallback_all:
        return citations
    dropped_set = set(dropped or [])
    resolved: list[Citation] = []
    for index, result in enumerate(results, start=1):
        if index in dropped_set:
            continue
        chunk = result.chunk
        resolved.append(
            Citation(
                work=_REFERENCE_DISPLAY_NAMES.get(chunk.work, chunk.work),
                chapter=chunk.chapter,
                verse=chunk.verse,
                text=chunk.text,
            )
        )
    return resolved


def validate_stream_output(
    full_text: str,
    results: list[SearchResult],
    birth_context: dict[str, Any] | None = None,
    ui_mode: UiMode = "markdown",
    *,
    fallback_all: bool = False,
    question: str = "",
    language: SupportedLanguage = "en",
) -> tuple[str, list[Citation], ValidationResult]:
    """Validate assembled stream output identically to LLMSynthesizer.synthesize."""
    if ui_mode == "openui":
        stripped = strip_openui_fences(full_text)
        extracted = extract_openui_text(stripped)
        if extracted is not None:
            validation = validate_answer(extracted, birth_context, results)
            cleaned_program = strip_dropped_citations_from_openui(
                stripped, validation.citations_dropped
            )
            bad_keys = failed_claim_sentence_keys(validation.flags)
            if bad_keys:
                cleaned_program = strip_bad_sentences_from_openui(
                    cleaned_program, bad_keys, sentence_key
                )
            validation.cleaned_answer = cleaned_program
            citations = _resolve_citations(
                cleaned_program, results, validation.citations_dropped,
                fallback_all=fallback_all,
            )
            return cleaned_program, citations, validation
        # Interrupted or malformed OpenUI program: never return raw OpenUI
        # code to the client. Show a deterministic reading from the chart and
        # references the model already received.
        fb_text = build_openui_fallback(
            question or "Consultation",
            results,
            birth_context=birth_context,
            language=language,
            notice="The answer was interrupted before it finished. Showing a short summary. Please retry.",
        )
        validation = ValidationResult(
            valid=False,
            flags=[
                ValidationFlag(
                    kind="format_error",
                    message="OpenUI answer was incomplete or malformed",
                    detail="",
                )
            ],
            cleaned_answer=fb_text,
        )
        citations = _resolve_citations(fb_text, results, [], fallback_all=True)
        return fb_text, citations, validation
    clean_answer = _clean_answer_text(full_text)
    validation = validate_answer(clean_answer, birth_context, results)
    citations = _resolve_citations(
        validation.cleaned_answer, results, validation.citations_dropped,
        fallback_all=fallback_all,
    )
    return validation.cleaned_answer, citations, validation


def _clean_answer_text(text: str) -> str:
    """Normalize repeated LLM phrases while keeping any emitted References section for validation."""
    return _clean_repeated_phrases(text).rstrip()


class LLMSynthesizer(BaseSynthesizer):
    """Generates answers via an LLM provider (optional [ai] extra).

    Providers:
    - "openai": OpenAI-compatible API (also serves local models via base_url)
    - "google": Google GenAI API
    - "ollama": Local offline inference via Ollama (OpenAI-compatible)
    """

    def __init__(
        self,
        provider: str = "openai",
        model: str | None = None,
        api_key: str | None = None,
        base_url: str | None = None,
    ) -> None:
        self.provider = provider
        if model is None:
            if provider == "ollama":
                model = os.environ.get("OLLAMA_MODEL", "qwen2.5:3b")
            elif provider == "google":
                model = GOOGLE_PRIMARY_MODEL
            else:
                model = "gpt-4o-mini"
        self.model = model
        self._api_key = api_key
        self._base_url = base_url
        self._client: Any = None
        self.last_notice = None
        self.last_fallback_reason = None
        self.fallback_used = False

    def synthesize(
        self,
        question: str,
        results: list[SearchResult],
        birth_context: dict[str, Any] | None = None,
        language: SupportedLanguage = "en",
        ui_mode: UiMode = "markdown",
        chat_history: list[dict] | None = None,
    ) -> Answer:
        intent = classify_intent(question)
        prompt = build_prompt(
            question, results, birth_context, language=language, intent=intent, chat_history=chat_history
        )
        sys_prompt = get_system_prompt(language, intent=intent, ui_mode=ui_mode)
        self.last_notice = None
        self.last_fallback_reason = None
        self.fallback_used = False
        try:
            try:
                text = self._complete(prompt, system_prompt=sys_prompt)
            except TypeError:
                text = self._complete(prompt)
            if ui_mode == "openui":
                stripped = strip_openui_fences(text)
                extracted = extract_openui_text(stripped)
                if extracted is not None:
                    validation = validate_answer(extracted, birth_context, results)
                    cleaned_program = strip_dropped_citations_from_openui(
                        stripped, validation.citations_dropped
                    )
                    bad_keys = failed_claim_sentence_keys(validation.flags)
                    if bad_keys:
                        cleaned_program = strip_bad_sentences_from_openui(
                            cleaned_program, bad_keys, sentence_key
                        )
                    validation.cleaned_answer = cleaned_program
                    return Answer(
                        question=question,
                        answer=cleaned_program,
                        citations=_resolve_citations(
                            cleaned_program, results, validation.citations_dropped
                        ),
                        model=self.model,
                        validation=validation,
                    )
                # Malformed OpenUI output: do not return unvalidated; validate via markdown path.
            clean_answer = _clean_answer_text(text)
            # Task 13 step 1: validate the LLM answer against the chart
            # context it was given; drop unsupported/out-of-range citations
            # and flag any placement/date/yoga/Sade Sati mismatch.
            validation = validate_answer(clean_answer, birth_context, results)
            return Answer(
                question=question,
                answer=validation.cleaned_answer,
                citations=_resolve_citations(
                    validation.cleaned_answer, results, validation.citations_dropped
                ),
                model=self.model,
                validation=validation,
            )
        except Exception as e:
            fb = FallbackSynthesizer()
            notice_prefix = (
                "9router"
                if (self._base_url and "20128" in self._base_url)
                else (
                    "Ollama"
                    if self.provider == "ollama"
                    else ("OpenAI" if self.provider == "openai" else "Gemini")
                )
            )
            self.last_notice = AI_UNAVAILABLE_NOTICE
            self.last_fallback_reason = f"{notice_prefix} ({self.model}): {e}"
            self.fallback_used = True
            if ui_mode == "openui":
                notice_str = (
                    f"{notice_prefix} service temporarily unavailable ({e}). "
                    "Retrieved classical scriptural citations."
                )
                ans = fb.synthesize(
                    question,
                    results,
                    birth_context,
                    language=language,
                    ui_mode="openui",
                    notice=notice_str,
                )
                ans.fallback_reason = self.last_fallback_reason
                return ans
            ans = fb.synthesize(question, results, birth_context, language=language, ui_mode=ui_mode)
            ans.answer = (
                f"*[Notice: {notice_prefix} service temporarily unavailable ({e}). "
                "Retrieved classical scriptural citations:]*\n\n" + ans.answer
            )
            ans.fallback_reason = self.last_fallback_reason
            return ans

    def _complete(self, prompt: str, system_prompt: str = SYSTEM_PROMPT) -> str:
        if self.provider in ("openai", "ollama"):
            try:
                return self._complete_openai(prompt, system_prompt=system_prompt)
            except Exception as e:
                google_key = os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY")
                if google_key:
                    try:
                        return self._complete_google(prompt, system_prompt=system_prompt)
                    except Exception:
                        pass
                raise e
        if self.provider == "google":
            return self._complete_google(prompt, system_prompt=system_prompt)
        raise ValueError(f"Unknown LLM provider: {self.provider}")

    def _openai_client(self) -> Any:
        if self._client is None:
            try:
                from openai import OpenAI
            except ImportError as e:
                raise ImportError(
                    "The openai package is required for the openai/ollama "
                    "provider. Install it with: pip install 'nakshatra[ai]'"
                ) from e
            base_url: str | None
            api_key: str | None
            if self.provider == "ollama":
                base_url = (
                    self._base_url
                    or os.environ.get("OLLAMA_BASE_URL")
                    or os.environ.get("OLLAMA_HOST")
                    or "http://localhost:11434/v1"
                )
                if not base_url.endswith("/v1"):
                    base_url = f"{base_url.rstrip('/')}/v1"
                api_key = self._api_key or os.environ.get("OLLAMA_API_KEY") or "ollama"
            else:
                base_url = self._base_url or os.environ.get("OPENAI_BASE_URL")
                api_key = self._api_key or os.environ.get("OPENAI_API_KEY")
            self._client = OpenAI(
                api_key=api_key,
                base_url=base_url,
                timeout=_candidate_timeout_sec(),
                max_retries=0,
            )
        return self._client

    @staticmethod
    def _is_host_unreachable_error(exc: Exception) -> bool:
        """Return True only when the router/host itself is unreachable (not a single model timeout)."""
        name = type(exc).__name__.lower()
        msg = str(exc).lower()
        if "timeout" in name or "timed out" in msg or "readtimeout" in name:
            return False
        return any(
            k in name or k in msg
            for k in (
                "connecterror",
                "connectionrefused",
                "connection refused",
                "connection error",
                "unreachable",
                "name or service not known",
                "nodename nor servname",
                "failed to establish a new connection",
            )
        )

    @staticmethod
    def _is_connection_error(exc: Exception) -> bool:
        return LLMSynthesizer._is_host_unreachable_error(exc)

    def _discover_router_models(self, client: Any, base_url: str) -> list[str]:
        if not base_url or self.provider == "ollama":
            return []
        if os.environ.get("AI_AUTO_DISCOVER_MODELS", "true").lower().strip() in ("0", "false", "no"):
            return []
        now = time.monotonic()
        with _ROUTER_STATE_LOCK:
            cached = _DISCOVERED_MODELS_CACHE.get(base_url)
            if cached and cached[0] > now:
                return list(cached[1])
        try:
            resp = client.models.list(timeout=2.0)
            raw_ids = [
                str(getattr(m, "id", "")).strip()
                for m in (getattr(resp, "data", None) or [])
                if getattr(m, "id", None)
            ]
            chat_ids = [
                mid for mid in raw_ids
                if mid and not any(tok in mid.lower() for tok in _NON_CHAT_MODEL_TOKENS)
            ]
            chat_ids.sort(key=_model_priority_key)
        except Exception as exc:
            logger.debug("Router model discovery skipped for %s: %s", base_url, exc)
            chat_ids = []
        with _ROUTER_STATE_LOCK:
            _DISCOVERED_MODELS_CACHE[base_url] = (now + 300.0, chat_ids)
        return list(chat_ids)

    def _openai_candidates(self, client: Any = None) -> list[str]:
        candidates = [self.model]
        base_url = self._base_url or os.environ.get("OPENAI_BASE_URL") or ""
        extra_env = os.environ.get("AI_FALLBACK_MODELS", "")
        if extra_env:
            for item in extra_env.split(","):
                m = item.strip()
                if m and m not in candidates:
                    candidates.append(m)
        fallbacks: tuple[str, ...] = ()
        if base_url and "20128" in base_url:
            fallbacks = (
                "ag/gemini-3.8-flash",
                "gemini/gemini-3.5-flash-lite",
            )
        elif base_url:
            fallbacks = ("gemini/gemini-3.5-flash-lite", "gemini/gemini-3-flash-preview")
        for fallback in fallbacks:
            if fallback not in candidates:
                candidates.append(fallback)
        if client is not None and base_url:
            for discovered in self._discover_router_models(client, base_url):
                if discovered not in candidates:
                    candidates.append(discovered)
        filtered = _filter_cooldown_candidates(base_url, candidates)
        try:
            max_cands = max(1, int(os.environ.get("AI_MAX_FALLBACK_CANDIDATES", "6")))
        except ValueError:
            max_cands = 6
        return filtered[:max_cands]

    def _complete_openai(self, prompt: str, system_prompt: str = SYSTEM_PROMPT) -> str:
        client = self._openai_client()
        max_tokens = int(os.environ.get("MAX_OUTPUT_TOKENS", "4096"))
        base_url = self._base_url or os.environ.get("OPENAI_BASE_URL") or ""
        candidates = self._openai_candidates(client)
        cand_timeout = _candidate_timeout_sec()
        budget = _request_budget_sec()
        t_start = time.monotonic()

        last_err: Exception | None = None
        for cand in candidates:
            if time.monotonic() - t_start >= budget:
                break
            try:
                kwargs: dict[str, Any] = {
                    "model": cand,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.2,
                    "frequency_penalty": 0.3,
                    "presence_penalty": 0.2,
                    "timeout": cand_timeout,
                    "max_tokens": max_tokens,
                }
                response = client.chat.completions.create(**kwargs)
                self.model = cand
                return str(response.choices[0].message.content)
            except Exception as e:
                last_err = e
                if self._is_host_unreachable_error(e):
                    break
                _mark_model_cooldown(base_url, cand)
                continue
        if last_err:
            raise last_err
        raise RuntimeError("OpenAI completion failed")

    def _complete_google(self, prompt: str, system_prompt: str = SYSTEM_PROMPT) -> str:
        rotation_models = list(GOOGLE_ROTATION_MODELS)
        candidates = [self.model]
        for m in rotation_models:
            if m not in candidates:
                candidates.append(m)

        if self._client is None:
            try:
                from google import genai  # type: ignore[import-not-found,import-untyped]
                from google.genai import types  # type: ignore[import-not-found,import-untyped]
            except ImportError as e:
                raise ImportError(
                    "The google-genai package is required for the google "
                    "provider. Install it with: pip install 'nakshatra[ai]'"
                ) from e
            api_key = (
                self._api_key
                or os.environ.get("GOOGLE_API_KEY")
                or os.environ.get("GEMINI_API_KEY")
            )
            # Guard against invalid tokens and enforce strict timeout
            if api_key and api_key.startswith("AQ."):
                raise ValueError(
                    "GOOGLE_API_KEY is an Antigravity token, not a Google AI Studio key."
                )
            http_options = (
                types.HttpOptions(timeout=15000) if hasattr(types, "HttpOptions") else None
            )
            if http_options:
                self._client = genai.Client(api_key=api_key, http_options=http_options)
            else:
                self._client = genai.Client(api_key=api_key)

        last_err: Exception | None = None
        full_contents = f"{system_prompt}\n\n{prompt}"
        # Task 13 step 5: same decoding controls as the OpenAI calls.
        config = _google_generation_config()
        for cand in candidates:
            try:
                response = self._client.models.generate_content(
                    model=cand, contents=full_contents, config=config
                )
                self.model = cand
                return str(response.text)
            except Exception as e:
                last_err = e
                err_str = str(e)
                # Rotate immediately if model hits 429 quota exhaustion or 503 unavailable
                if (
                    "429" in err_str
                    or "RESOURCE_EXHAUSTED" in err_str
                    or "503" in err_str
                    or "UNAVAILABLE" in err_str
                    or "404" in err_str
                    or "NOT_FOUND" in err_str
                ):
                    continue
                raise

        if last_err:
            raise last_err
        raise RuntimeError("Google GenAI completion failed without error")

    def synthesize_stream(
        self,
        question: str,
        results: list[SearchResult],
        birth_context: dict[str, Any] | None = None,
        language: SupportedLanguage = "en",
        ui_mode: UiMode = "markdown",
        chat_history: list[dict] | None = None,
    ) -> Iterator[str]:
        intent = classify_intent(question)
        prompt = build_prompt(
            question, results, birth_context, language=language, intent=intent, chat_history=chat_history
        )
        sys_prompt = get_system_prompt(language, intent=intent, ui_mode=ui_mode)
        notice_prefix = (
            "9router"
            if (self._base_url and "20128" in self._base_url)
            else (
                "Ollama"
                if self.provider == "ollama"
                else ("OpenAI" if self.provider == "openai" else "Gemini")
            )
        )
        # Task 13 step 4: never append a second (fallback) answer after
        # partial LLM tokens. Buffer the count: the fallback may only be
        # yielded when ZERO tokens were produced; otherwise end the stream
        # with a short interruption notice and no second answer.
        self.last_notice = None
        self.last_fallback_reason = None
        self.fallback_used = False
        yielded = 0
        try:
            if self.provider == "google":
                inner = self._stream_google(prompt, system_prompt=sys_prompt)
            elif self.provider in ("openai", "ollama"):
                inner = self._stream_openai(prompt, system_prompt=sys_prompt)
            else:
                try:
                    inner = iter([self._complete(prompt, system_prompt=sys_prompt)])
                except TypeError:
                    inner = iter([self._complete(prompt)])
            for token in inner:
                yielded += 1
                yield token
        except Exception as e:
            self.last_fallback_reason = f"{notice_prefix} ({self.model}): {e}"
            if yielded > 0:
                yield (
                    "\n\n*[Notice: "
                    f"{notice_prefix} stream interrupted ({e}): "
                    "the answer above is incomplete. Please try again.]*"
                )
                return
            self.last_notice = AI_UNAVAILABLE_NOTICE
            self.fallback_used = True
            fb = FallbackSynthesizer()
            if ui_mode == "openui":
                notice_str = (
                    f"{notice_prefix} service temporarily unavailable ({e}). "
                    "Retrieved classical scriptural citations."
                )
                yield fb.synthesize(
                    question,
                    results,
                    birth_context,
                    language=language,
                    ui_mode="openui",
                    notice=notice_str,
                ).answer
                return
            yield f"*[Notice: {notice_prefix} service temporarily unavailable ({e}). Retrieved classical scriptural citations:]*\n\n"
            yield from fb.synthesize_stream(question, results, birth_context, language=language)

    def _stream_openai(self, prompt: str, system_prompt: str = SYSTEM_PROMPT) -> Iterator[str]:
        client = self._openai_client()
        max_tokens = int(os.environ.get("MAX_OUTPUT_TOKENS", "4096"))
        base_url = self._base_url or os.environ.get("OPENAI_BASE_URL") or ""
        candidates = self._openai_candidates(client)
        cand_timeout = _candidate_timeout_sec()
        budget = _request_budget_sec()
        t_start = time.monotonic()

        last_err: Exception | None = None
        for cand in candidates:
            if time.monotonic() - t_start >= budget:
                break
            had_content = False
            try:
                kwargs: dict[str, Any] = {
                    "model": cand,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.2,
                    "frequency_penalty": 0.3,
                    "presence_penalty": 0.2,
                    "stream": True,
                    "timeout": cand_timeout,
                    "max_tokens": max_tokens,
                }
                response = client.chat.completions.create(**kwargs)
                for chunk in response:
                    if chunk.choices and chunk.choices[0].delta and chunk.choices[0].delta.content:
                        had_content = True
                        yield str(chunk.choices[0].delta.content)
                if had_content:
                    self.model = cand
                    return
            except Exception as e:
                # Task 13 step 4: if this candidate already yielded tokens,
                # do NOT try the next candidate: that would stream a second
                # complete answer after the partial one. Fail instead; the
                # caller ends the stream with an interruption notice.
                if had_content:
                    raise
                last_err = e
                if self._is_host_unreachable_error(e):
                    break
                _mark_model_cooldown(base_url, cand)
                continue
        if last_err:
            raise last_err

    def _stream_google(self, prompt: str, system_prompt: str = SYSTEM_PROMPT) -> Iterator[str]:
        rotation_models = list(GOOGLE_ROTATION_MODELS)
        candidates = [self.model]
        for m in rotation_models:
            if m not in candidates:
                candidates.append(m)

        if self._client is None:
            from google import genai  # type: ignore[import-not-found,import-untyped]
            from google.genai import types  # type: ignore[import-not-found,import-untyped]

            api_key = (
                self._api_key
                or os.environ.get("GOOGLE_API_KEY")
                or os.environ.get("GEMINI_API_KEY")
            )
            if api_key and api_key.startswith("AQ."):
                raise ValueError(
                    "GOOGLE_API_KEY is an Antigravity token, not a Google AI Studio key."
                )
            http_options = (
                types.HttpOptions(timeout=15000) if hasattr(types, "HttpOptions") else None
            )
            if http_options:
                self._client = genai.Client(api_key=api_key, http_options=http_options)
            else:
                self._client = genai.Client(api_key=api_key)

        last_err: Exception | None = None
        full_contents = f"{system_prompt}\n\n{prompt}"
        # Task 13 step 5: same decoding controls as the OpenAI calls.
        config = _google_generation_config()
        yielded_any = False
        for cand in candidates:
            try:
                stream_response = self._client.models.generate_content_stream(
                    model=cand, contents=full_contents, config=config
                )
                self.model = cand
                for chunk in stream_response:
                    if chunk.text:
                        yielded_any = True
                        yield str(chunk.text)
                return
            except Exception as e:
                last_err = e
                err_str = str(e)
                # Task 13 step 4: if any tokens were already yielded, do NOT
                # continue to the next model: that would append a second
                # complete answer after the partial one. Fail instead; the
                # caller ends the stream with an interruption notice.
                if yielded_any:
                    raise
                if (
                    "429" in err_str
                    or "RESOURCE_EXHAUSTED" in err_str
                    or "503" in err_str
                    or "UNAVAILABLE" in err_str
                    or "404" in err_str
                    or "NOT_FOUND" in err_str
                ):
                    continue
                raise

        if last_err:
            raise last_err


class OllamaSynthesizer(LLMSynthesizer):
    """Local offline LLM synthesis via Ollama (qwen2.5:3b)."""

    def __init__(
        self,
        model: str = "qwen2.5:3b",
        base_url: str = "http://localhost:11434/v1",
        api_key: str = "ollama",
    ) -> None:
        super().__init__(
            provider="ollama",
            model=model,
            api_key=api_key,
            base_url=base_url,
        )

class FallbackSynthesizer(BaseSynthesizer):
    """Deterministic synthesizer that formats retrieved references verbatim.

    Used when no LLM provider is configured: the answer is the
    numbered reference list, so the pipeline works end-to-end
    without API keys.
    """

    def synthesize(  # type: ignore[override]
        self,
        question: str,
        results: list[SearchResult],
        birth_context: dict[str, Any] | None = None,
        language: SupportedLanguage = "en",
        ui_mode: UiMode = "markdown",
        chat_history: list[dict] | None = None,
        notice: str | None = None,
    ) -> Answer:
        if ui_mode == "openui":
            openui_text = build_openui_fallback(
                question,
                results,
                birth_context=birth_context,
                language=language,
                notice=notice,
            )
            return Answer(
                question=question,
                answer=openui_text,
                citations=[
                    Citation(
                        work=r.chunk.work,
                        chapter=r.chunk.chapter,
                        verse=r.chunk.verse,
                        text=r.chunk.text,
                    )
                    for r in results[:4]
                ],
                model="fallback",
            )
        is_ne = (language or "").lower().strip() in ("ne", "nepali", "nep")
        if not results:
            return Answer(
                question=question,
                answer=(
                    "यस प्रश्नका लागि ग्रन्थहरूमा कुनै सान्दर्भिक श्लोक वा सन्दर्भ फेला परेन।"
                    if is_ne
                    else "No relevant references were found in the corpus for this question."
                ),
                model="fallback",
            )
        top_ref = results[0]
        intent = classify_intent(question)
        lines = [
            f"तपाईंको प्रश्न '{question}' सम्बन्धी शास्त्रीय सन्दर्भहरू:"
            if is_ne
            else f"Regarding your question '{question}':"
        ]
        top_text = top_ref.chunk.text.splitlines()[0] if top_ref.chunk.text else ""
        first_sentence = (
            top_ref.chunk.text.split(".")[0]
            if "." in top_ref.chunk.text
            else top_ref.chunk.text[:140]
        )

        if intent == ConsultationIntent.NATAL_IDENTITY:
            if is_ne:
                lines.append(
                    f"\n### १. कुण्डलीको मूल संरचना र लग्न स्वरूप\nशास्त्रीय ग्रन्थ ({top_ref.chunk.work}) अनुसार: {top_text} [१]"
                )
                lines.append("\n### २. मानसिक-भावनात्मक धरातल र चन्द्र-नक्षत्र")
                for index, result in enumerate(results[:3], start=1):
                    clean_t = result.chunk.text.replace("\n", " ").strip()
                    lines.append(
                        f"- **[{index}] {result.chunk.work}** (अध्याय {result.chunk.chapter or 'सामान्य'}, श्लोक {result.chunk.verse or 'सूत्र'}): {clean_t}"

                    )
                lines.append(
                    "\n### ३. आत्मिक उद्देश्य र आत्मकारक ग्रह (सूर्य र आत्मकारक)\nसूर्य र आत्मकारक ग्रहले यस जीवनको मूल आत्मिक लक्ष्य र चेतनाको दिशालाई निर्देशित गर्दछन्।"
                )
                lines.append(
                    "\n### ४. मुख्य सामर्थ्य, शुभ योग र आत्म-विकास\nकुण्डलीका शुभ योग तथा ग्रह बलले विशिष्ट आन्तरिक क्षमता र जीवनमा सन्तुलन प्रदान गर्दछन्।"
                )
            else:
                lines.append(
                    f"\n### 1. Ascendant and Chart Overview\nAccording to classical Jyotish authority ({top_ref.chunk.work}), {first_sentence.strip()} [1]."
                )
                lines.append(
                    "\n### 2. Moon and Nakshatra\nYour natal Moon and Nakshatra show how you react, what steadies you, and where you need support:"
                )
                for index, result in enumerate(results[:3], start=1):
                    clean_t = result.chunk.text.replace("\n", " ").strip()
                    lines.append(f"- **{_citation_label(index, result)}**: {clean_t}")
                lines.append(
                    "\n### 3. Sun and Atmakaraka\nThe Sun and Atmakaraka show where you seek recognition and which lessons repeat until you handle them directly."
                )
                lines.append(
                    "\n### 4. Strengths and Yogas\nPlanetary dignities and yogas in this chart point to strengths you can build on with steady effort."
                )
        elif intent == ConsultationIntent.HEALTH_WELLNESS:
            if is_ne:
                lines.append(
                    f"\n### १. शारीरिक प्रकृति, रोग प्रतिरोधात्मक क्षमता र मुख्य फलादेश\nशास्त्रीय ग्रन्थ ({top_ref.chunk.work}) अनुसार: {top_text} [१]"
                )
                lines.append("\n### २. ज्योतिषीय आधार र संवेदनशील अङ्ग विश्लेषण")
                for index, result in enumerate(results[:3], start=1):
                    clean_t = result.chunk.text.replace("\n", " ").strip()
                    lines.append(
                        f"- **[{index}] {result.chunk.work}** (अध्याय {result.chunk.chapter or 'सामान्य'}, श्लोक {result.chunk.verse or 'सूत्र'}): {clean_t}"
                    )
                lines.append(
                    "\n### ३. स्वास्थ्य समय-तालिका (३ वटा स्पष्ट मिति दायरा YYYY-MM-DD)\n"
                    "विंशोत्तरी दशा तथा गोचर अनुसार स्वास्थ्य संरक्षण, उच्च ऊर्जा र संवेदनशीलता अवधिको निर्धारण गरिन्छ।"
                )
                lines.append(
                    "\n### ४. शास्त्रीय आयुर्वेदिक दिनचर्या र लाल किताब उपाय\n"
                    "- **४३ दिने मुख्य स्वास्थ्य उपाय**: लगातार ४३ दिन दिउँसो घामको प्रकाशमा गरिने ठोस व्यावहारिक उपाय (सूर्यास्त पछि कहिल्यै होइन)\n"
                    "- **आयुर्वेदिक आहार तथा जीव सेवा**: त्रिदोष सन्तुलन गर्ने आहार तथा गाई वा पशुपन्छीको सेवा\n"
                    "- **कडा सावधानी (निषेध)**: स्वास्थ्य रक्षाका लागि खानपान तथा आचरणमा पूर्ण संयम। [चिकित्सा सम्बन्धी परामर्शका लागि योग्य चिकित्सकको सल्लाह लिनुहोस्]"
                )
            else:
                lines.append(
                    f"\n### 1. Vitality Constitution & Physical Health Verdict\nAccording to classical Jyotish authority ({top_ref.chunk.work}), {first_sentence.strip()} [1]."
                )
                lines.append(
                    "\n### 2. Astrological Mechanism & Vulnerability Mapping\nNatal Lagna (vitality), 6th house (Roga Bhava), and 8th house (Ayur Bhava) govern physical constitution and biological resilience:"
                )
                for index, result in enumerate(results[:3], start=1):
                    clean_t = result.chunk.text.replace("\n", " ").strip()
                    lines.append(f"- **{_citation_label(index, result)}**: {clean_t}")
                lines.append(
                    "\n### 3. Chronobiological & Health Sensitivity Windows\nBiological vitality and immunity fluctuate according to active Vimshottari dasha sub-periods and key planetary transits affecting Tanu and Roga Bhavas."
                )
                lines.append(
                    "\n### 4. Classical Ayurvedic & Lal Kitab Health Regimen\n"
                    "- **43-Day Daytime Health Upaya**: Perform classical daytime remedies strictly between sunrise and sunset (never after sunset).\n"
                    "- **Dietary & Lifestyle Dharma**: Cultivate doshic balance through seasonal Ayurvedic nutrition, hydration, and creature seva.\n"
                    "- **Inviolable Savdhani (Strict Precaution)**: Avoid irregular sleep cycles, maintain dietary discipline, and observe classical health taboos. [Note: Astrological wellness insights do not replace professional medical care.]"
                )
        elif intent == ConsultationIntent.REMEDIAL:
            if is_ne:
                lines.append(
                    f"\n### १. प्रत्यक्ष फलादेश र मुख्य शास्त्रीय निर्णय\nशास्त्रीय ग्रन्थ ({top_ref.chunk.work}) अनुसार: {top_text} [१]"
                )
                lines.append("\n### २. ज्योतिषीय आधार र प्रामाणिक सूत्र")
                for index, result in enumerate(results[:3], start=1):
                    clean_t = result.chunk.text.replace("\n", " ").strip()
                    lines.append(
                        f"- **[{index}] {result.chunk.work}** (अध्याय {result.chunk.chapter or 'सामान्य'}, श्लोक {result.chunk.verse or 'सूत्र'}): {clean_t}"
                    )
                lines.append(
                    "\n### ३. व्यावहारिक मार्गदर्शन तथा समय सिद्धान्त\nविंशोत्तरी महादशा, अन्तर्दशा तथा चन्द्र राशिका आधारमा सक्रिय गोचर प्रभाव अनुसार समय निर्धारण गरिन्छ।"
                )
                lines.append(
                    "\n### ४. प्रामाणिक वैदिक तथा लाल किताब उपाय\n- **४३ दिने मुख्य उपाय**: लगातार ४३ दिन दिउँसो गरिने ठोस व्यावहारिक उपाय\n- **कडा सावधानी (निषेध)**: लाल किताब अनुसार कहिल्यै गर्न नहुने काम वा निषेध"
                )
            else:
                lines.append(
                    f"\n### 1. Core Afflictions & Karmic Imbalances\nAccording to classical Jyotish authority ({top_ref.chunk.work}), {first_sentence.strip()} [1]."
                )
                lines.append("\n### 2. Primary 43-Day Daytime Lal Kitab Upaya")
                for index, result in enumerate(results[:3], start=1):
                    clean_t = result.chunk.text.replace("\n", " ").strip()
                    lines.append(f"- **{_citation_label(index, result)}**: {clean_t}")
                lines.append(
                    "\n### 3. Creature & Household Seva\nSupport daytime charitable seva (feeding birds, cows, or dogs) and align home energetic harmony."
                )
                lines.append(
                    "\n### 4. Inviolable Savdhani (Strict Behavioral Precautions)\nMaintain ethical conduct, avoid prohibited items at home, and strictly observe classical planetary taboos."
                )
        else:
            if is_ne:
                lines.append(
                    f"\n### १. प्रत्यक्ष फलादेश र मुख्य शास्त्रीय निर्णय\nशास्त्रीय ग्रन्थ ({top_ref.chunk.work}) अनुसार: {top_text} [१]"
                )
                lines.append("\n### २. ज्योतिषीय आधार र प्रामाणिक सूत्र")
                for index, result in enumerate(results[:3], start=1):
                    clean_t = result.chunk.text.replace("\n", " ").strip()
                    lines.append(
                        f"- **[{index}] {result.chunk.work}** (अध्याय {result.chunk.chapter or 'सामान्य'}, श्लोक {result.chunk.verse or 'सूत्र'}): {clean_t}"
                    )
                lines.append(
                    "\n### ३. व्यावहारिक मार्गदर्शन तथा समय सिद्धान्त\nविंशोत्तरी महादशा, अन्तर्दशा तथा चन्द्र राशिका आधारमा सक्रिय गोचर प्रभाव अनुसार समय निर्धारण गरिन्छ।"
                )
                lines.append(
                    "\n### ४. प्रामाणिक वैदिक तथा लाल किताब उपाय\n- **नित्य नियम**: सम्बन्धित ग्रहको वैदिक वा बीज मन्त्र जप गर्नुहोस्।\n- **सावधानी**: नकारात्मक आचरण, अनुचित लेनदेन तथा लाल किताब अनुसार निषेधित कार्यहरूबाट टाढा रहनुहोस्।"
                )
            else:
                first_sentence = (
                    top_ref.chunk.text.split(".")[0]
                    if "." in top_ref.chunk.text
                    else top_ref.chunk.text[:140]
                )
                lines.append(
                    f"\n### 1. Direct Verdict & Classical Principle\nAccording to classical Jyotish authority ({top_ref.chunk.work}), {first_sentence.strip()} [1]."
                )
                lines.append("\n### 2. Astrological Mechanism & Scriptural Grounding")
                for index, result in enumerate(results[:3], start=1):
                    clean_t = result.chunk.text.replace("\n", " ").strip()
                    lines.append(f"- **{_citation_label(index, result)}**: {clean_t}")
                lines.append(
                    "\n### 3. Concrete Guidelines & Timing Principles\nTiming and manifestation are governed by the active Vimshottari Dasha sub-periods and key planetary transits relative to the natal Moon."
                )
                lines.append(
                    "\n### 4. Classical Remediation & Dharmic Alignment\n- **Primary Upaya**: Recite the designated Beeja Mantra of the relevant planetary lord.\n- **Savdhani (Precaution)**: Maintain ethical conduct, support daytime charitable seva, and avoid classical planetary taboos."
                )

        return Answer(
            question=question,
            answer="\n".join(lines),
            citations=[
                Citation(
                    work=_REFERENCE_DISPLAY_NAMES.get(result.chunk.work, result.chunk.work),
                    chapter=result.chunk.chapter,
                    verse=result.chunk.verse,
                    text=result.chunk.text,
                )
                for result in results
            ],
            model="fallback",
        )

    def synthesize_stream(
        self,
        question: str,
        results: list[SearchResult],
        birth_context: dict[str, Any] | None = None,
        language: SupportedLanguage = "en",
        ui_mode: UiMode = "markdown",
        chat_history: list[dict] | None = None,
    ) -> Iterator[str]:
        ans = self.synthesize(
            question, results, birth_context, language=language, ui_mode=ui_mode, chat_history=chat_history
        )
        yield ans.answer
