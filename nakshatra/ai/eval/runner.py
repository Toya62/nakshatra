"""Offline and live multi-model evaluation runner for Nakshatra AI."""

from __future__ import annotations

import os
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from nakshatra.ai.prompts import ConsultationIntent, classify_intent
from nakshatra.ai.retrieval import SearchResult
from nakshatra.ai.synthesize import BaseSynthesizer, LLMSynthesizer

GOLDEN_EVAL_QUESTIONS: list[tuple[str, ConsultationIntent]] = [
    ("What does my Saturn period mean for my career?", ConsultationIntent.CAREER_FINANCE),
    ("When will my career improve?", ConsultationIntent.EVENT_PREDICTION),
    ("What business or profession suits my 10th house?", ConsultationIntent.CAREER_FINANCE),
    ("How is my financial stability this year?", ConsultationIntent.CAREER_FINANCE),
    ("When will I get married?", ConsultationIntent.EVENT_PREDICTION),
    ("What does my 7th house say about my spouse?", ConsultationIntent.RELATIONSHIP),
    ("How does Venus placement affect my marriage?", ConsultationIntent.RELATIONSHIP),
    ("Tell me about my health and vitality", ConsultationIntent.HEALTH_WELLNESS),
    ("Which health periods require caution for me?", ConsultationIntent.HEALTH_WELLNESS),
    ("What are the remedies for Sade Sati?", ConsultationIntent.REMEDIAL),
    ("Give me a Lal Kitab remedy for my Saturn placement", ConsultationIntent.REMEDIAL),
    ("What remedies help strengthen my Moon?", ConsultationIntent.REMEDIAL),
    ("Tell me about my personality and Lagna", ConsultationIntent.NATAL_IDENTITY),
    ("What are my core strengths and weaknesses?", ConsultationIntent.NATAL_IDENTITY),
    ("What is Gajakesari Yoga?", ConsultationIntent.CONCEPTUAL),
    ("Explain Neecha Bhanga Raj Yoga", ConsultationIntent.CONCEPTUAL),
    ("When will Saturn transit affect my Moon sign?", ConsultationIntent.EVENT_PREDICTION),
    ("When will my current Antardasha end?", ConsultationIntent.EVENT_PREDICTION),
    ("What do my active Yogas indicate?", ConsultationIntent.NATAL_IDENTITY),
    ("Is Jupiter transit favorable for promotion?", ConsultationIntent.CAREER_FINANCE),
]


@dataclass
class CandidateConfig:
    name: str
    provider: str
    model: str
    api_key_env: str
    base_url: str | None = None
    cost_per_1k_tokens_usd: float = 0.001


DEFAULT_CANDIDATES: list[CandidateConfig] = [
    CandidateConfig(
        name="gemini-3.8-flash",
        provider="google",
        model="gemini-3.8-flash",
        api_key_env="GOOGLE_API_KEY",
        cost_per_1k_tokens_usd=0.00035,
    ),
    CandidateConfig(
        name="gpt-4o-mini",
        provider="openai",
        model="gpt-4o-mini",
        api_key_env="OPENAI_API_KEY",
        cost_per_1k_tokens_usd=0.00060,
    ),
    CandidateConfig(
        name="qwen2.5-72b-hf",
        provider="huggingface",
        model="Qwen/Qwen2.5-72B-Instruct",
        api_key_env="HF_API_KEY",
        base_url="https://router.huggingface.co/v1",
        cost_per_1k_tokens_usd=0.00090,
    ),
    CandidateConfig(
        name="llama3.1-70b-hf",
        provider="huggingface",
        model="meta-llama/Llama-3.1-70B-Instruct",
        api_key_env="HF_API_KEY",
        base_url="https://router.huggingface.co/v1",
        cost_per_1k_tokens_usd=0.00090,
    ),
]


@dataclass
class EvalAnswerMetrics:
    question: str
    intent: str
    has_citation: bool
    citation_precision: float
    date_accuracy: float
    dasha_focus: bool
    english_only: bool
    latency_ms: float
    estimated_cost_usd: float


@dataclass
class ModelEvalSummary:
    candidate: str
    model: str
    skipped: bool = False
    skip_reason: str = ""
    total_questions: int = 0
    citation_coverage: float = 0.0
    avg_citation_precision: float = 0.0
    avg_date_accuracy: float = 0.0
    dasha_focus_rate: float = 0.0
    english_only_rate: float = 0.0
    median_latency_ms: float = 0.0
    total_estimated_cost_usd: float = 0.0
    per_question: list[EvalAnswerMetrics] = field(default_factory=list)


def _extract_running_dasha_lords(birth_context: dict[str, Any] | None) -> list[str]:
    if not isinstance(birth_context, dict):
        return []
    dashas = birth_context.get("dashas") or {}
    lords: list[str] = []
    for key in ("current_md", "current_ad"):
        period = dashas.get(key)
        if isinstance(period, dict) and period.get("lord"):
            lord = str(period["lord"]).lower()
            if lord == "north node":
                lord = "rahu"
            elif lord == "south node":
                lord = "ketu"
            lords.append(lord)
    return lords


def evaluate_candidate(
    candidate: CandidateConfig,
    synthesizer: BaseSynthesizer,
    questions: list[tuple[str, ConsultationIntent]],
    refs_provider: Callable[[str], list[SearchResult]],
    birth_context: dict[str, Any] | None = None,
) -> ModelEvalSummary:
    """Evaluate a synthesizer across the golden question set."""
    dasha_lords = _extract_running_dasha_lords(birth_context)
    metrics: list[EvalAnswerMetrics] = []
    for question, _expected_intent in questions:
        refs = refs_provider(question)
        t0 = time.perf_counter()
        ans = synthesizer.synthesize(
            question,
            refs,
            birth_context=birth_context,
            language="en",
            ui_mode="markdown",
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        val = ans.validation
        cit_prec = (
            float(val.citation_precision)
            if val is not None and val.citation_precision is not None
            else (1.0 if ans.citations else 0.0)
        )
        date_acc = (
            float(val.date_placement_match_rate)
            if val is not None and val.date_placement_match_rate is not None
            else 1.0
        )
        ans_lower = ans.answer.lower()
        dasha_ok = True if not dasha_lords else any(lord in ans_lower for lord in dasha_lords)
        english_ok = not bool(re.search(r"[\u0900-\u097F]", ans.answer))
        est_tokens = max(1, (len(question) + len(ans.answer)) // 4)
        est_cost = (est_tokens / 1000.0) * candidate.cost_per_1k_tokens_usd
        metrics.append(
            EvalAnswerMetrics(
                question=question,
                intent=classify_intent(question).value,
                has_citation=len(ans.citations) > 0,
                citation_precision=cit_prec,
                date_accuracy=date_acc,
                dasha_focus=dasha_ok,
                english_only=english_ok,
                latency_ms=elapsed_ms,
                estimated_cost_usd=est_cost,
            )
        )

    n = len(metrics) or 1
    latencies = sorted(m.latency_ms for m in metrics)
    mid = len(latencies) // 2
    median_lat = latencies[mid] if latencies else 0.0
    return ModelEvalSummary(
        candidate=candidate.name,
        model=candidate.model,
        total_questions=len(metrics),
        citation_coverage=sum(1 for m in metrics if m.has_citation) / n,
        avg_citation_precision=sum(m.citation_precision for m in metrics) / n,
        avg_date_accuracy=sum(m.date_accuracy for m in metrics) / n,
        dasha_focus_rate=sum(1 for m in metrics if m.dasha_focus) / n,
        english_only_rate=sum(1 for m in metrics if m.english_only) / n,
        median_latency_ms=median_lat,
        total_estimated_cost_usd=sum(m.estimated_cost_usd for m in metrics),
        per_question=metrics,
    )


def _build_live_synthesizer(candidate: CandidateConfig) -> BaseSynthesizer | None:
    api_key = os.environ.get(candidate.api_key_env)
    if candidate.provider == "google" and not api_key:
        api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        return None
    if candidate.provider == "google":
        return LLMSynthesizer(provider="google", model=candidate.model, api_key=api_key)
    return LLMSynthesizer(
        provider="openai",
        model=candidate.model,
        api_key=api_key,
        base_url=candidate.base_url,
    )


def run_model_comparison(
    candidates: list[CandidateConfig] | None = None,
    questions: list[tuple[str, ConsultationIntent]] | None = None,
    refs_provider: Callable[[str], list[SearchResult]] | None = None,
    birth_context: dict[str, Any] | None = None,
    synthesizer_factory: Callable[[CandidateConfig], BaseSynthesizer | None] | None = None,
) -> list[ModelEvalSummary]:
    """Run comparison across candidate models, skipping any without API keys."""
    cand_list = candidates or DEFAULT_CANDIDATES
    q_list = questions or GOLDEN_EVAL_QUESTIONS
    factory = synthesizer_factory or _build_live_synthesizer
    if refs_provider is None:
        from nakshatra.ai.service import RAGService

        retriever = RAGService().load("index")

        def _default_refs(q: str) -> list[SearchResult]:
            return retriever.search(q, top_k=4)

        refs_fn: Callable[[str], list[SearchResult]] = _default_refs
    else:
        refs_fn = refs_provider

    summaries: list[ModelEvalSummary] = []
    for cand in cand_list:
        synth = factory(cand)
        if synth is None:
            summaries.append(
                ModelEvalSummary(
                    candidate=cand.name,
                    model=cand.model,
                    skipped=True,
                    skip_reason=f"Missing API key env {cand.api_key_env}",
                )
            )
            continue
        summaries.append(
            evaluate_candidate(cand, synth, q_list, refs_fn, birth_context=birth_context)
        )
    return summaries
