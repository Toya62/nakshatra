"""Offline & live model comparison tests (Phase 4)."""

from __future__ import annotations

from test_golden_eval import _golden_chart, _golden_refs

from nakshatra.ai.eval.runner import (
    DEFAULT_CANDIDATES,
    GOLDEN_EVAL_QUESTIONS,
    run_model_comparison,
)
from nakshatra.ai.synthesize import LLMSynthesizer


def test_eval_models_offline_comparison(monkeypatch):
    chart_dict = _golden_chart()
    refs = _golden_refs()

    def stub_factory(cand):
        synth = LLMSynthesizer(provider="openai", model=cand.model, api_key="test")
        answer_text = (
            "During your Mercury Mahadasha and Saturn Antardasha, Saturn and Jupiter dashas "
            "shape career stability and dharma [1]."
        )
        monkeypatch.setattr(synth, "_complete", lambda *a, **kw: answer_text)
        return synth

    summaries = run_model_comparison(
        candidates=DEFAULT_CANDIDATES,
        questions=GOLDEN_EVAL_QUESTIONS,
        refs_provider=lambda _q: refs,
        birth_context=chart_dict,
        synthesizer_factory=stub_factory,
    )
    assert len(summaries) == 4
    for s in summaries:
        assert not s.skipped
        assert s.total_questions == 20
        assert s.citation_coverage == 1.0
        assert s.dasha_focus_rate == 1.0
        assert s.english_only_rate == 1.0


def test_eval_models_skips_missing_keys(monkeypatch):
    for var in ("GOOGLE_API_KEY", "GEMINI_API_KEY", "OPENAI_API_KEY", "HF_API_KEY"):
        monkeypatch.delenv(var, raising=False)
    summaries = run_model_comparison(
        candidates=DEFAULT_CANDIDATES,
        questions=GOLDEN_EVAL_QUESTIONS[:2],
        refs_provider=lambda _q: _golden_refs(),
        birth_context=_golden_chart(),
    )
    assert len(summaries) == 4
    assert all(s.skipped for s in summaries)
