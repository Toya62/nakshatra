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
import os
import re
from abc import ABC, abstractmethod
from collections.abc import Iterator
from typing import Any, Literal

from pydantic import BaseModel, Field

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
from nakshatra.ai.validate import ValidationResult, validate_answer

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
GOOGLE_TEMPERATURE = 0.35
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


class BaseSynthesizer(ABC):
    """Interface for answer synthesizers."""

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


def _citation_label(index: int, result: SearchResult) -> str:
    """Format '[n] Work, Chapter X, Verse Y' for the prompt."""
    parts = [result.chunk.work]
    if result.chunk.chapter:
        parts.append(f"Chapter {result.chunk.chapter}")
    if result.chunk.verse:
        parts.append(f"Verse {result.chunk.verse}")
    return f"[{index}] {' '.join(parts)}"


# Task 13 step 7 — prompt token budget. The budget counts the whole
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
    for English text — a soft budget that prevents gross context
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
    lines = ["References:"]
    for index, result in enumerate(results, start=1):
        lines.append(f"{_citation_label(index, result)}: {result.chunk.text}")
    lines.append("")
    if birth_context:
        ayanamsa = birth_context.get("ayanamsa", "jhora_lahiri")
        zodiac = birth_context.get("zodiac", "sidereal")
        house_sys = birth_context.get("house_system", "WholeSign")
        lines.append(
            f"[Lineage: {zodiac.capitalize()} Zodiac | Ayanamsa: {ayanamsa} | "
            f"Houses: {house_sys} | Engine: Swiss Ephemeris]"
        )
        compact_ctx = _compact_birth_context(birth_context)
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
        # birth_context["partial_context"] — surface it here so the model
        # knows the context is partial and must not invent the missing data.
        partial = birth_context.get("partial_context")
        if isinstance(partial, list) and partial:
            missing = ", ".join(str(part) for part in partial)
            lines.append(
                "PARTIAL CONTEXT WARNING: the birth chart context above is "
                f"INCOMPLETE — the following could not be calculated: {missing}. "
                "Treat the chart as partial ground truth only. Do NOT invent, "
                "guess, or fill in the missing parts from general knowledge; "
                "answer only from what is actually provided, and say plainly "
                "which part of the answer the missing data prevents you from giving."
            )
        lines.append("")
        lines.append(
            "CRITICAL DIRECTIVE: The seeker's birth chart, planetary placements, and exact Dasha date ranges "
            "are ALREADY PROVIDED above. DO NOT claim that birth details are missing or ask the seeker for their birth data. "
            "Directly answer their question using the specific placements, house lords, active transits, and exact dasha date ranges."
        )
    else:
        lines.append(
            "[Note: No birth chart context provided for this query. Answer using classical Jyotish principles directly. "
            "Explain the interpretive framework clearly, and guide the seeker to provide their exact birth date, "
            "time, and location to calculate personalized date ranges down to specific months and weeks.]\n"
        )

    # Include conversation history for multi-turn context
    if chat_history:
        lines.append("\nConversation History (most recent last):")
        for msg in chat_history[-10:]:  # Last 10 messages max
            role = msg.get("role", "user") if isinstance(msg, dict) else getattr(msg, "role", "user")
            content = msg.get("content", "") if isinstance(msg, dict) else getattr(msg, "content", "")
            if role == "user":
                lines.append(f"Seeker: {content}")
            else:
                lines.append(f"Jyotishi: {content}")
        lines.append("")

    lines.append(f"Question: {question}")

    if intent == ConsultationIntent.NATAL_IDENTITY:
        if is_ne:
            lines.append(
                "आत्म-स्वरूप तथा कुण्डली परिचय निर्देशन (अनिवार्य):\n"
                "कुनै पनि भूमिका वा अनावश्यक सम्बोधन नगरी सिधै निम्न ४ भागमा प्रामाणिक उत्तर दिनुहोस्:\n"
                "### १. कुण्डलीको मूल संरचना र लग्न स्वरूप\n"
                "लग्न राशि, लग्नेशको स्थिति र बल, बाह्य व्यक्तित्व, शारीरिक ऊर्जा, त्रिदोष (वात/पित्त/कफ) प्रकृति र संसारमा व्यक्त हुने स्वरूप।\n\n"
                "### २. मानसिक-भावनात्मक धरातल र चन्द्र-नक्षत्र\n"
                "चन्द्र राशि, जन्म नक्षत्र, पाउ, र नक्षत्र स्वामी। भित्री मानसिक प्रवृत्ति, संवेगात्मक आवश्यकता, धैर्यता र भावनात्मक शक्ति।\n\n"
                "### ३. आत्मिक उद्देश्य र आत्मकारक ग्रह (सूर्य र आत्मकारक)\n"
                "सूर्यको स्थिति, आत्मकारक ग्रह, र यस जन्मको मूल आत्मिक लक्ष्य तथा चेतनाको दिशा।\n\n"
                "### ४. मुख्य सामर्थ्य, शुभ योग र आत्म-विकास\n"
                "सक्रिय शुभ योगहरू, जन्मजात प्रतिभा, र जीवनमा सन्तुलन तथा उन्नतिको लागि ध्यान दिनुपर्ने पक्षहरू।\n\n"
                "कडा सावधानी:\n"
                "- आत्म-परिचयको प्रश्नमा अनावश्यक जागिरको फारम भर्ने मिति वा कुकुरलाई रोटी खुवाउने जस्ता असान्दर्भिक कुरा नथोपर्नुहोस्।\n"
                "- अष्टकवर्गका सबै १२ राशिका अङ्कहरू फोन नम्बर जस्तै नसुनाउनुहोस्।\n"
                "- अन्त्यमा सन्दर्भ सूची नदोहोर्‍याउनुहोस्।"
            )
        else:
            lines.append(
                "NATAL IDENTITY & COSMIC PROFILE DIRECTIVE (MANDATORY):\n"
                "Deliver a profound, calculation-backed natal character, psychological, and soul analysis like a master Jyotishi. "
                "Zero conversational fluff, zero greetings (NO 'Dear seeker', NO pleasantries). "
                "Synthesize your classical mastery with the provided scriptural excerpts, citing them with bracketed numbers like [1] or [2]. "
                "Structure your response strictly into these 4 sections:\n"
                "### 1. Cosmic Blueprint & Ascendant Archetype\n"
                "Synthesize the seeker's Ascendant (Lagna) sign, Lagna Lord placement and dignity, outward personality, physical vitality, "
                "primary temperament (Prakriti: Vata/Pitta/Kapha), and how they project their persona into the world.\n\n"
                "### 2. Emotional Landscape & Mind (Chandra & Nakshatra)\n"
                "Synthesize the Moon sign, Nakshatra, Pada, and Nakshatra Lord. Explain the instinctive emotional wiring, subconscious inclinations, "
                "mental resilience, intuition, and core emotional security needs.\n\n"
                "### 3. Soul Purpose & Driving Vitality (Surya & Karakas)\n"
                "Synthesize the Sun placement, Atmakaraka (soul significator planet), and highest aspirational calling in this incarnation. "
                "What core lesson and mastery does their soul seek?\n\n"
                "### 4. Key Strengths, Yogas & Karmic Evolution\n"
                "Synthesize active auspicious Yogas (e.g. Pancha Mahapurusha, Budhaditya, Ruchaka), innate superpowers and natural talents, "
                "along with the primary karmic growth opportunities to cultivate.\n\n"
                "CRITICAL GUARDRAILS:\n"
                "- Do NOT invent job application windows, do NOT force calendar dates, and do NOT prescribe daily dog-feeding or Lal Kitab daytime remedies when answering about natal identity and self-knowledge!\n"
                "- Do NOT recite telephone-directory lists of all 12 signs' Ashtakavarga numbers.\n"
                "- Do NOT append a redundant 'References:' or 'Citations:' bibliography list at the end of your response, as the platform interface automatically renders dedicated interactive citation cards below your answer."
            )
    elif intent == ConsultationIntent.REMEDIAL:
        if is_ne:
            # Task 13 step 6: aligned with SYSTEM_PROMPT_NE_REMEDIAL — the
            # old directive used different section headings (verdict / sutra /
            # timing guidance) from the EN remedial system prompt, so system
            # and user prompts disagreed in NE mode. These 4 sections now
            # match the NE system prompt exactly, as the EN directive does.
            lines.append(
                "प्रामाणिक लाल किताब तथा वैदिक उपाय निर्देशन (अनिवार्य):\n"
                "सिधै निम्न ४ भागमा प्रामाणिक उत्तर दिनुहोस्:\n"
                "### १. मुख्य ग्रह पीडा र कर्मगत असन्तुलन\n"
                "कुण्डलीमा देखिएको मुख्य ग्रह पीडा, त्यसको यकिन भाव स्थिति, घर र गम्भीरता तथा शास्त्रीय कारण [१], [२]।\n\n"
                "### २. ४३ दिने मुख्य दिउँसो लाल किताब उपाय\n"
                "सूर्योदयदेखि सूर्यास्तको बीचमा लगातार ४३ दिन गरिने ठोस, व्यावहारिक दिउँसो उपाय।\n\n"
                "### ३. जीव सेवा तथा घरेलु व्यवस्था\n"
                "गाई, कुकुर, चरा वा माछालाई आहार दिने व्यावहारिक सेवा वा घरको ऊर्जा व्यवस्थापन।\n\n"
                "### ४. कडा सावधानी (निषेध)\n"
                "लाल किताब अनुसार कहिल्यै गर्न नहुने काम, नलिने कुरा वा घरमा नराख्ने कुरा — कडा शास्त्रीय निषेधहरू।"
            )
        else:
            lines.append(
                "REMEDIAL & UPAAYA DIRECTIVE (MANDATORY):\n"
                "Structure your response strictly into these 4 sections:\n"
                "### 1. Core Afflictions & Karmic Imbalances\n"
                "Identify the afflicted planet, house placement, severity, and root karmic cause. Cite relevant classical verses with [1], [2].\n\n"
                "### 2. Primary 43-Day Daytime Lal Kitab Upaya\n"
                "Exact practical daytime remedy to be performed consecutively for 43 days between sunrise and sunset.\n\n"
                "### 3. Creature & Household Seva\n"
                "Specific animal feeding (cows, dogs, birds, fish) or home energetic rectification.\n\n"
                "### 4. Inviolable Savdhani (Strict Behavioral Precautions)\n"
                "Strict classical Lal Kitab taboos: what to NEVER accept, do, or keep at home."
            )
    elif intent == ConsultationIntent.CAREER_FINANCE:
        if is_ne:
            lines.append(
                "पेशा तथा आर्थिक परामर्श निर्देशन (अनिवार्य):\n"
                "सिधै निम्न ४ भागमा प्रामाणिक उत्तर दिनुहोस्:\n"
                "### १. व्यावसायिक क्षमता र कर्म क्षेत्र\n"
                "दशम भाव, दशमेश, अमात्यकारक ग्रह र स्वाभाविक कर्म क्षमता।\n\n"
                "### २. ज्योतिषीय आधार र समय चक्र\n"
                "सक्रिय महादशा/अन्तर्दशा, गोचर र अष्टकवर्गको अनुकूलता।\n\n"
                "### ३. यकिन समय-तालिका (३ वटा स्पष्ट मिति दायरा YYYY-MM-DD)\n"
                "तयारीको समय, मुख्य उन्नतिको समय, र सतर्कताको समय।\n\n"
                "### ४. व्यावसायिक उन्नति र लाल किताब सावधानी\n"
                "व्यावसायिक वृद्धिका लागि नैतिक आचरण र लाल किताबका नियमहरू।"
            )
        else:
            lines.append(
                "CAREER & FINANCIAL CONSULTATION DIRECTIVE (MANDATORY):\n"
                "Structure your response strictly into these 4 sections:\n"
                "### 1. Professional Aptitude & Natal Calling\n"
                "10th house, 10th lord, Amatyakaraka, vocational yogas, and natural professional gifts.\n\n"
                "### 2. Astrological Mechanism & Operating Dasha-Transit Triggers\n"
                "Operating dasha sub-periods activating 10th/2nd/6th/11th houses, Jupiter/Saturn transits, and SAV strength. Cite classical verses with [1], [2].\n\n"
                "### 3. Concrete Career Milestone Windows\n"
                "Provide 3 distinct ISO date ranges:\n"
                "- **Window 1: Preparation & Application Window (YYYY-MM-DD to YYYY-MM-DD)**\n"
                "- **Window 2: Peak Favorable Window (YYYY-MM-DD to YYYY-MM-DD)**\n"
                "- **Window 3: Caution & Delay Factor (YYYY-MM-DD to YYYY-MM-DD)**\n\n"
                "### 4. Vocational Alignment & Lal Kitab Precaution\n"
                "Strategic professional advice and relevant ethical Lal Kitab guidance."
            )
    elif intent == ConsultationIntent.RELATIONSHIP:
        if is_ne:
            lines.append(
                "वैवाहिक तथा सम्बन्ध परामर्श निर्देशन (अनिवार्य):\n"
                "सिधै निम्न ४ भागमा प्रामाणिक उत्तर दिनुहोस्:\n"
                "### १. वैवाहिक स्वरूप र सप्तम भाव विश्लेषण\n"
                "सप्तम भाव, सप्तमेश, शुक्र/बृहस्पतिको स्थिति र दम्पती सम्बन्ध।\n\n"
                "### २. जीवनसाथीको स्वभाव र भावनात्मक सामन्जस्य\n"
                "जीवनसाथीको चरित्र, स्वभाव र चन्द्र राशिको तालमेल।\n\n"
                "### ३. सम्बन्ध तथा विवाहको यकिन समय-तालिका (YYYY-MM-DD)\n"
                "सक्रिय दशा र गोचर अनुसार विवाह वा सम्बन्ध सुधारका स्पष्ट समय दायरा।\n\n"
                "### ४. पारिवारिक सुख र लाल किताब सावधानी\n"
                "दाम्पत्य सुखका लागि व्यावहारिक नियम र लाल किताब निषेधहरू।"
            )
        else:
            lines.append(
                "RELATIONSHIP & MARRIAGE CONSULTATION DIRECTIVE (MANDATORY):\n"
                "Structure your response strictly into these 4 sections:\n"
                "### 1. Natal Relationship Blueprint & 7th House Dynamics\n"
                "7th house, 7th lord, Venus/Jupiter dignity, Darakaraka, and partnership tendencies.\n\n"
                "### 2. Spouse Archetype & Emotional Compatibility\n"
                "Demeanor, qualities, and emotional nature of the partner; Moon-to-Moon relational harmony. Cite classical verses with [1], [2].\n\n"
                "### 3. Relationship & Marriage Timing Windows\n"
                "Concrete date ranges under active dasha sub-periods and Jupiter/Saturn transits to 7th or Lagna।\n\n"
                "### 4. Relational Harmony Practices & Lal Kitab Savdhani\n"
                "Actionable relationship wisdom, healthy communication boundaries, and Lal Kitab precautions."
            )
    elif intent == ConsultationIntent.HEALTH_WELLNESS:
        if is_ne:
            lines.append(
                "स्वास्थ्य तथा कल्याण परामर्श निर्देशन (अनिवार्य):\n"
                "कुनै पनि भूमिका वा अनावश्यक सम्बोधन नगरी सिधै निम्न ४ भागमा प्रामाणिक उत्तर दिनुहोस्:\n"
                "### १. शारीरिक प्रकृति, रोग प्रतिरोधात्मक क्षमता र मुख्य फलादेश\n"
                "शारीरिक स्वास्थ्य, त्रिदोष (वात/पित्त/कफ) धातु सन्तुलन, लग्न र सूर्यको जीवनी शक्ति (प्राण) को स्पष्ट निर्णय।\n\n"
                "### २. ज्योतिषीय आधार र संवेदनशील अङ्ग विश्लेषण\n"
                "लग्न (तनु भाव), ६औं (रोग भाव), र ८औं (आयु भाव) का स्वामी, ग्रह स्थिति, विंशोत्तरी दशा, गोचर (शनि/राहु/चन्द्राष्टम), र अष्टकवर्ग (SAV)। ग्रन्थका सन्दर्भहरूलाई [१], [२] ले प्रमाणित गर्नुहोस्।\n\n"
                "### ३. स्वास्थ्य समय-तालिका (३ वटा स्पष्ट मिति दायरा YYYY-MM-DD)\n"
                "- **पहिलो समय: स्वास्थ्य संरक्षण तथा पूर्वतयारी (YYYY-MM-DD देखि YYYY-MM-DD सम्म)**\n"
                "- **दोस्रो समय: उच्च ऊर्जा तथा स्वास्थ्य लाभ (YYYY-MM-DD देखि YYYY-MM-DD सम्म)**\n"
                "- **तेस्रो समय: संवेदनशीलता, विश्राम र सावधानी (YYYY-MM-DD देखि YYYY-MM-DD सम्म)**\n\n"
                "### ४. शास्त्रीय आयुर्वेदिक दिनचर्या र लाल किताब उपाय\n"
                "- **४३ दिने मुख्य स्वास्थ्य उपाय**: [लगातार ४३ दिन दिउँसो घामको प्रकाशमा गरिने उपाय - सूर्यास्त पछि कहिल्यै होइन]\n"
                "- **आयुर्वेदिक आहार तथा जीव सेवा**: [त्रिदोष सन्तुलन गर्ने आहार, दिनचर्या, र जीव सेवा]\n"
                "- **कडा सावधानी (निषेध)**: [स्वास्थ्य रक्षाका लागि लाल किताब र आयुर्वेद अनुसार निषेध]\n\n"
                "कडा सावधानी:\n"
                "- स्वास्थ्य परामर्शमा जागिर वा 'Application Window' जस्ता असान्दर्भिक शब्द कहिल्यै प्रयोग नगर्नुहोस्।\n"
                "- लाल किताबका सम्पूर्ण उपायहरू सूर्योदय र सूर्यास्तको बीचमा मात्र गरिनुपर्छ (सूर्यास्त पछि कहिल्यै होइन)।\n"
                "- ज्योतिषीय परामर्श चिकित्सा उपचारको विकल्प होइन; चिकित्सकको सल्लाह लिन स्पष्ट निर्देशन दिनुहोस्।\n"
                "- अन्त्यमा सन्दर्भ सूची नदोहोर्‍याउनुहोस्।"
            )
        else:
            lines.append(
                "HEALTH & WELLNESS CONSULTATION DIRECTIVE (MANDATORY):\n"
                "Deliver a direct, calculation-backed health, vitality, and chronobiological analysis like a master Medical Jyotishi. "
                "Zero conversational fluff, zero greetings (NO 'Dear seeker', NO pleasantries). "
                "Synthesize your classical mastery with the provided scriptural excerpts, citing them with bracketed numbers like [1] or [2]. "
                "Structure your response strictly into these 4 sections:\n"
                "### 1. Vitality Constitution & Physical Health Verdict\n"
                "Immediate, definitive verdict on physical vitality, constitutional temperament (Ayurvedic Prakriti: Vata/Pitta/Kapha), "
                "Lagna immunity, and Sun's Prana in 1-2 definitive sentences.\n\n"
                "### 2. Astrological Mechanism & Vulnerability Mapping\n"
                "Ground your analysis in the calculated 1st house (Tanu/vitality), 6th house (Roga/acute ailments & digestive fire), "
                "8th house (Ayur/chronic vulnerabilities & longevity), their lords, operating Dasha periods, and transits (Saturn/Rahu/Chandrashtama). "
                "Map physiological vulnerabilities to classical sign/planet rulerships. Cite classical verses with [1], [2]. "
                "Do NOT mention unrelated financial significators (such as 2nd lord or Dhana karaka)!\n\n"
                "### 3. Chronobiological & Health Sensitivity Windows\n"
                "Provide 3 distinct date ranges in YYYY-MM-DD format:\n"
                "- **Window 1: Vitality Consolidation & Preventative Window (YYYY-MM-DD to YYYY-MM-DD)**\n"
                "- **Window 2: Peak Energy & Wellness Recovery Window (YYYY-MM-DD to YYYY-MM-DD)**\n"
                "- **Window 3: Sensitivity & Rest Phase (YYYY-MM-DD to YYYY-MM-DD)**\n\n"
                "### 4. Classical Ayurvedic & Lal Kitab Health Regimen\n"
                "- **43-Day Daytime Health Upaya**: [Continuous daytime action performed strictly between sunrise and sunset]\n"
                "- **Dietary & Lifestyle Dharma**: [Ayurvedic dietary balance for Vata/Pitta/Kapha, circadian routine, creature seva]\n"
                "- **Inviolable Savdhani (Strict Precaution)**: [Mandatory taboo: what to NEVER consume, do, or neglect]\n\n"
                "CRITICAL GUARDRAILS:\n"
                "- NEVER use vocational phrasing such as 'Application Window', 'Job Application', or 'Career' in a health consultation!\n"
                "- INVIOLABLE DAYTIME RULE: ALL Lal Kitab remedies MUST be performed strictly between sunrise and sunset in natural daylight. NEVER prescribe remedies 'after sunset', 'at night', or 'on Saturday evening'!\n"
                "- RESPONSIBLE MEDICAL BOUNDARY: Explicitly note that astrological wellness analysis does not replace professional medical diagnosis or treatment from licensed physicians.\n"
                "- Do NOT append a redundant 'References:' or 'Citations:' bibliography list at the end of your response."
            )
    elif intent == ConsultationIntent.CONCEPTUAL:
        if is_ne:
            lines.append(
                "शास्त्रीय अवधारणा निर्देशन (अनिवार्य):\n"
                "सिधै निम्न ४ भागमा प्रामाणिक व्याख्या दिनुहोस्:\n"
                "### १. शास्त्रीय परिभाषा र ग्रन्थको आधार\n"
                "महर्षि पराशर वा शास्त्रीय ग्रन्थ अनुसारको स्पष्ट परिभाषा र श्लोक सन्दर्भ [१]।\n\n"
                "### २. ज्योतिषीय आधार र निर्माण नियम\n"
                "ग्रहको स्थिति, भाव गणना, योगका सर्तहरू तथा भङ्गका नियम।\n\n"
                "### ३. व्यावहारिक जीवनमा प्रभाव र लक्षण\n"
                "मानव जीवन, चरित्र र घटनाक्रममा यसको प्रत्यक्ष अभिव्यक्ति।\n\n"
                "### ४. सकारात्मक रूपान्तरण र मार्गदर्शन\n"
                "यस शास्त्रीय सिद्धान्तलाई जीवन निर्माणमा कसरी सकारात्मक रूपमा प्रयोग गर्ने।"
            )
        else:
            lines.append(
                "CONCEPTUAL JYOTISH INSTRUCTION DIRECTIVE (MANDATORY):\n"
                "Structure your response strictly into these 4 sections:\n"
                "### 1. Classical Definition & Scriptural Foundation\n"
                "Definitive scriptural meaning citing classical verses [1], [2].\n\n"
                "### 2. Astrological Mechanism & Interpretive Rules\n"
                "Planetary mechanics, house combinations, dignities, and cancellations (bhanga).\n\n"
                "### 3. Real-World Manifestation & Case Analysis\n"
                "How the principle manifests in real human experience, character, and life events.\n\n"
                "### 4. Dharmic Synthesis & Constructive Perspective\n"
                "Evolutionary spiritual purpose and practical guidance."
            )
    else:
        # Default: Event Prediction (4-Pillar Timing Layout)
        if is_ne:
            lines.append(
                "\nभाषा निर्देशन: सोधकर्ताको भाषा नेपाली भएकाले सम्पूर्ण परामर्श, विश्लेषण तथा उपायहरू "
                "अत्यन्त शुद्ध, आदरार्थी, स्पष्ट तथा शास्त्रीय नेपाली भाषामा प्रस्तुत गर्नुहोस्।\n"
                "अनिवार्य संरचना निर्देशन:\n"
                "कुनै पनि भूमिका वा अनावश्यक सम्बोधन नगरी सिधै निम्न ४ भागमा प्रामाणिक उत्तर दिनुहोस्:\n"
                "### १. प्रत्यक्ष फलादेश र मुख्य निर्णय\n"
                "### २. ज्योतिषीय आधार र गणितीय प्रमाण\n"
                "### ३. यकिन समय-तालिका (३ वटा स्पष्ट मिति दायरा YYYY-MM-DD)\n"
                "### ४. प्रामाणिक लाल किताब उपाय तथा सावधानी\n"
                "- **४३ दिने मुख्य उपाय**: [कुण्डली सन्दर्भबाट लगातार ४३ दिन दिउँसो गरिने ठोस उपाय]\n"
                "- **जीव सेवा / पारिवारिक नियम**: [गाई, कुकुर, वा चराचुरुङ्गीलाई आहार]\n"
                "- **कडा सावधानी (निषेध)**: [लाल किताब अनुसार कहिल्यै गर्न नहुने काम वा निषेध]\n\n"
                "कुनै पनि खण्डमा एउटै वाक्य नदोहोर्‍याउनुहोस्; प्रत्येक खण्डमा फरक र ठोस विषयवस्तु दिनुहोस्।\n"
                "अन्त्यमा सन्दर्भ सूची नदोहोर्‍याउनुहोस्।"
            )
        else:
            lines.append(
                "PREDICTION ARCHITECTURE DIRECTIVE (MANDATORY):\n"
                "Deliver a direct, calculation-backed prediction like a seasoned master astrologer. "
                "Zero conversational fluff, zero greetings (NO 'Dear seeker', NO pleasantries). "
                "Synthesize your classical mastery with the provided scriptural excerpts, citing them with bracketed numbers like [1] or [2]. "
                "Structure your response strictly into these 4 sections:\n"
                "### 1. Direct Verdict & Timing\n"
                "Immediate point-blank answer and direct outcome in 1-2 definitive sentences.\n\n"
                "### 2. Astrological Mechanism & Calculation Proof\n"
                "Cite the exact calculated planetary placements, house rulerships, active Mahadasha/Antardasha/Pratyantardasha periods, "
                "transits, and Sarvashtakavarga (SAV) bindu scores from the context. Cite relevant classical verses with [1], [2].\n\n"
                "### 3. Concrete Timeline Windows\n"
                "Provide 3 distinct date ranges in YYYY-MM-DD format:\n"
                "- **Window 1: Preparation & Foundation Window (YYYY-MM-DD to YYYY-MM-DD)**\n"
                "- **Window 2: Peak Favorable Window (YYYY-MM-DD to YYYY-MM-DD)**\n"
                "- **Window 3: Caution & Delay Factor (YYYY-MM-DD to YYYY-MM-DD)**\n\n"
                "### 4. Classical Lal Kitab Prescription\n"
                "- **43-Day Daytime Upaya**: [Continuous daytime action from the context]\n"
                "- **Creature / Household Seva**: [Specific animal feeding or household alignment]\n"
                "- **Inviolable Savdhani (Strict Precaution)**: [Mandatory taboo: what to NEVER do or keep at home]\n\n"
                "Do NOT repeat sentences across sections; every section must contain unique, concrete substance.\n"
                "Never recite ancient mathematical calculation algorithms, table numbers, or worked-out arithmetic examples from the commentary texts. "
                "Do NOT append a redundant 'References:' or 'Citations:' bibliography list at the end of your response, as the platform interface automatically renders dedicated interactive citation cards below your answer."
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
                    work=chunk.work,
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


def _strip_trailing_references(text: str) -> str:
    """Strip redundant trailing References/Citations section from LLM output.

    The frontend UI renders dedicated interactive citation cards from structured
    metadata, so a raw text bibliography at the bottom of the answer creates
    duplicate visual display.
    """
    cleaned = _clean_repeated_phrases(text)
    pattern = (
        r"(?i)\n+(?:###?\s*)?(?:references|citations|classical citations|shloka citations|"
        r"सन्दर्भहरू?|उद्धरणहरू?)\s*:?\s*\n+.*$"
    )
    return re.sub(pattern, "", cleaned, flags=re.DOTALL).rstrip()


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
                    validation.cleaned_answer = cleaned_program
                    return Answer(
                        question=question,
                        answer=cleaned_program,
                        citations=extract_citations(cleaned_program, results),
                        model=self.model,
                        validation=validation,
                    )
                # Malformed OpenUI output: do not return unvalidated; validate via markdown path.
            clean_answer = _strip_trailing_references(text)
            # Task 13 step 1: validate the LLM answer against the chart
            # context it was given; drop unsupported/out-of-range citations
            # and flag any placement/date/yoga/Sade Sati mismatch.
            validation = validate_answer(clean_answer, birth_context, results)
            return Answer(
                question=question,
                answer=validation.cleaned_answer,
                citations=extract_citations(validation.cleaned_answer, results),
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
            if ui_mode == "openui":
                notice_str = (
                    f"{notice_prefix} service temporarily unavailable ({e}). "
                    "Retrieved classical scriptural citations."
                )
                return fb.synthesize(
                    question,
                    results,
                    birth_context,
                    language=language,
                    ui_mode="openui",
                    notice=notice_str,
                )
            ans = fb.synthesize(question, results, birth_context, language=language, ui_mode=ui_mode)
            ans.answer = (
                f"*[Notice: {notice_prefix} service temporarily unavailable ({e}). "
                "Retrieved classical scriptural citations:]*\n\n" + ans.answer
            )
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
                timeout=30.0,
            )
        return self._client

    def _complete_openai(self, prompt: str, system_prompt: str = SYSTEM_PROMPT) -> str:
        client = self._openai_client()
        max_tokens = int(os.environ.get("MAX_OUTPUT_TOKENS", "4096"))
        candidates = [self.model]
        for fallback in ("gemini/gemini-3.5-flash-lite", "gemini/gemini-3-flash-preview"):
            if fallback not in candidates:
                candidates.append(fallback)

        last_err: Exception | None = None
        for cand in candidates:
            try:
                kwargs: dict[str, Any] = {
                    "model": cand,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.35,
                    "frequency_penalty": 0.3,
                    "presence_penalty": 0.2,
                    "timeout": 30.0,
                    "max_tokens": max_tokens,
                }
                response = client.chat.completions.create(**kwargs)
                self.model = cand
                return str(response.choices[0].message.content)
            except Exception as e:
                last_err = e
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
            if yielded > 0:
                yield (
                    "\n\n*[Notice: "
                    f"{notice_prefix} stream interrupted ({e}) — "
                    "the answer above is incomplete. Please try again.]*"
                )
                return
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
        candidates = [self.model]
        for fallback in ("gemini/gemini-3.5-flash-lite", "gemini/gemini-3-flash-preview"):
            if fallback not in candidates:
                candidates.append(fallback)

        last_err: Exception | None = None
        for cand in candidates:
            try:
                kwargs: dict[str, Any] = {
                    "model": cand,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.35,
                    "frequency_penalty": 0.3,
                    "presence_penalty": 0.2,
                    "stream": True,
                    "timeout": 30.0,
                    "max_tokens": max_tokens,
                }
                response = client.chat.completions.create(**kwargs)
                had_content = False
                for chunk in response:
                    if chunk.choices and chunk.choices[0].delta and chunk.choices[0].delta.content:
                        had_content = True
                        yield str(chunk.choices[0].delta.content)
                if had_content:
                    self.model = cand
                    return
            except Exception as e:
                # Task 13 step 4: if this candidate already yielded tokens,
                # do NOT try the next candidate — that would stream a second
                # complete answer after the partial one. Fail instead; the
                # caller ends the stream with an interruption notice.
                if had_content:
                    raise
                last_err = e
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
                # continue to the next model — that would append a second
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
                    f"\n### 1. Cosmic Blueprint & Ascendant Archetype\nAccording to classical Jyotish authority ({top_ref.chunk.work}), {first_sentence.strip()} [1]."
                )
                lines.append(
                    "\n### 2. Emotional Landscape & Mind (Chandra & Nakshatra)\nNatal Moon and Nakshatra placements govern instinctive emotional perception, intuitive discernment, and inner resilience:"
                )
                for index, result in enumerate(results[:3], start=1):
                    clean_t = result.chunk.text.replace("\n", " ").strip()
                    lines.append(f"- **{_citation_label(index, result)}**: {clean_t}")
                lines.append(
                    "\n### 3. Soul Purpose & Driving Vitality (Surya & Karakas)\nThe Sun and Atmakaraka anchor the highest aspirational calling and core lessons of this incarnation."
                )
                lines.append(
                    "\n### 4. Key Strengths, Yogas & Karmic Evolution\nActive planetary dignities and auspicious Yogas grant distinct natural superpowers to develop throughout life."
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
                    work=result.chunk.work,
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
