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
    ("When will my Sade Sati start and end?", ConsultationIntent.EVENT_PREDICTION),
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
    generic_filler_rate: float = 0.0
    per_question: list[EvalAnswerMetrics] = field(default_factory=list)


def answer_divergence(a: str, b: str) -> float:
    """1 - Jaccard similarity of content words; 1.0 means fully distinct."""
    stop = {
        "the", "a", "an", "is", "in", "of", "and", "to", "your", "you", "are",
        "it", "this", "that", "with", "for", "from", "on", "as", "at", "by",
        "be", "has", "have", "will", "when", "what", "how", "my", "its", "or",
    }
    wa = {w for w in re.findall(r"[a-z]+", (a or "").lower()) if w not in stop}
    wb = {w for w in re.findall(r"[a-z]+", (b or "").lower()) if w not in stop}
    if not wa and not wb:
        return 0.0
    if not wa or not wb:
        return 1.0
    return 1.0 - len(wa & wb) / len(wa | wb)


def generic_filler_rate(answers: list[str], threshold: float = 0.8) -> float:
    """Fraction of answer pairs that are near-identical (Jaccard >= threshold).

    A candidate that returns the same generic paragraph for different
    questions scores close to 1.0 here; distinct answers score near 0.
    """
    pairs = 0
    generic = 0
    for i in range(len(answers)):
        for j in range(i + 1, len(answers)):
            pairs += 1
            if 1.0 - answer_divergence(answers[i], answers[j]) >= threshold:
                generic += 1
    return (generic / pairs) if pairs else 0.0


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
    answer_texts: list[str] = []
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
        answer_texts.append(ans.answer)
        val = ans.validation
        cit_prec = (
            float(val.citation_precision)
            if val is not None and val.citation_precision is not None
            else (1.0 if ans.citations else 0.0)
        )
        # M3 (fix list): a candidate with no validation object scores 0
        # on date accuracy, never a perfect 1.0 by default.
        date_acc = (
            float(val.date_placement_match_rate)
            if val is not None and val.date_placement_match_rate is not None
            else 0.0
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
    if not latencies:
        median_lat = 0.0
    elif len(latencies) % 2 == 1:
        median_lat = latencies[len(latencies) // 2]
    else:
        mid = len(latencies) // 2
        median_lat = (latencies[mid - 1] + latencies[mid]) / 2.0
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
        generic_filler_rate=generic_filler_rate(answer_texts),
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

        try:
            retriever = RAGService().load("index")
        except Exception as exc:  # missing or unloadable index: skip, do not raise
            return [
                ModelEvalSummary(
                    candidate=cand.name,
                    model=cand.model,
                    skipped=True,
                    skip_reason=f"Reference index unavailable: {exc}",
                )
                for cand in cand_list
            ]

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


# ---------------------------------------------------------------------------
# Report writer (M2): a live comparison run writes docs/ai-model-eval-report.md
# ---------------------------------------------------------------------------

def _rank_score(summary: ModelEvalSummary) -> float:
    """Mean of the four quality rates; higher is better."""
    return (
        summary.avg_date_accuracy
        + summary.avg_citation_precision
        + summary.dasha_focus_rate
        + summary.english_only_rate
    ) / 4.0


def pick_winner(summaries: list[ModelEvalSummary]) -> ModelEvalSummary | None:
    """Best non-skipped candidate by rank score, ties broken by lower latency."""
    ran = [s for s in summaries if not s.skipped and s.total_questions > 0]
    if not ran:
        return None
    return max(ran, key=lambda s: (_rank_score(s), -s.median_latency_ms))


def write_eval_report(
    summaries: list[ModelEvalSummary],
    path: str = "docs/ai-model-eval-report.md",
    questions: int | None = None,
) -> ModelEvalSummary | None:
    """Write the model comparison report and return the winner (or None)."""
    from datetime import datetime, timezone
    from pathlib import Path

    winner = pick_winner(summaries)
    date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    n_q = questions if questions is not None else (summaries[0].total_questions if summaries else 0)
    lines: list[str] = [
        "# Nakshatra AI model evaluation report",
        "",
        f"Date: {date_str}",
        f"Questions: {n_q} golden questions, English-only consultation.",
        f"Ranking: mean of date accuracy, citation precision, dasha focus, "
        f"English-only rate; ties broken by lower median latency.",
        "",
    ]
    if winner is None:
        lines += [
            "## Winner: none",
            "",
            "No candidate completed the run. Every candidate was skipped, "
            "most likely because its API key env var is unset. Set the keys "
            "and re-run: `python -m nakshatra.ai.eval.runner`.",
            "",
        ]
    else:
        lines += [
            f"## Winner: {winner.candidate} (`{winner.model}`)",
            "",
            f"Rank score {_rank_score(winner):.3f} (date accuracy "
            f"{winner.avg_date_accuracy:.3f}, citation precision "
            f"{winner.avg_citation_precision:.3f}, dasha focus "
            f"{winner.dasha_focus_rate:.3f}, English-only "
            f"{winner.english_only_rate:.3f}), median latency "
            f"{winner.median_latency_ms:.0f} ms, estimated cost "
            f"${winner.total_estimated_cost_usd:.4f} for {winner.total_questions} answers.",
            "",
            "Wire only the winner as the HF default (if it is a HF model); "
            "a HF model that did not win stays dormant behind "
            "`AI_PROVIDER=huggingface` and must not outrank Google.",
            "",
        ]
    lines += [
        "## Per-candidate results",
        "",
        "| Candidate | Model | Skipped | Citation cov. | Citation prec. | Date acc. | Dasha focus | English-only | Median latency (ms) | Est. cost (USD) |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for s in summaries:
        if s.skipped:
            lines.append(
                f"| {s.candidate} | `{s.model}` | yes ({s.skip_reason}) | - | - | - | - | - | - | - |"
            )
        else:
            lines.append(
                f"| {s.candidate} | `{s.model}` | no | {s.citation_coverage:.3f} | "
                f"{s.avg_citation_precision:.3f} | {s.avg_date_accuracy:.3f} | "
                f"{s.dasha_focus_rate:.3f} | {s.english_only_rate:.3f} | "
                f"{s.median_latency_ms:.0f} | {s.total_estimated_cost_usd:.4f} |"
            )
    lines += ["", "## How to re-run", "", "```bash", "python -m nakshatra.ai.eval.runner", "```", ""]
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text("\n".join(lines), encoding="utf-8")
    return winner


if __name__ == "__main__":
    import sys

    _summaries = run_model_comparison()
    _out = sys.argv[1] if len(sys.argv) > 1 else "docs/ai-model-eval-report.md"
    _winner = write_eval_report(_summaries, _out)
    if _winner is None:
        print(f"No candidate completed the run. Report written to {_out}.")
    else:
        print(f"Winner: {_winner.candidate} ({_winner.model}). Report written to {_out}.")
