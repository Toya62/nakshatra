"""Tests for OpenUI Lang prompt instructions, fallback serialization, and API routing."""

from __future__ import annotations

from fastapi.testclient import TestClient

from nakshatra.ai.corpus import CorpusChunk
from nakshatra.ai.openui import build_openui_fallback, get_openui_instructions
from nakshatra.ai.retrieval import SearchResult
from nakshatra.ai.synthesize import FallbackSynthesizer, LLMSynthesizer, get_system_prompt
from nakshatra.api import app


def _sample_results() -> list[SearchResult]:
    chunk = CorpusChunk(
        id="bphs-24-10",
        work="Brihat Parashara Hora Shastra",
        chapter="24",
        verse="10",
        text="Sun in the 10th house confers leadership, renown, and authority.",
        source_file="corpus/bphs.txt",
        char_start=0,
        char_end=64,
        tier="classical",
    )
    return [SearchResult(chunk=chunk, score=0.92)]


def test_openui_system_prompt_appends_spec():
    en_prompt = get_system_prompt("en", ui_mode="openui")
    ne_prompt = get_system_prompt("ne", ui_mode="openui")
    assert "VedicReading" in en_prompt
    assert "GrahaCard" in en_prompt
    assert "OPENUI LANG OUTPUT MODE" in en_prompt
    assert "Devanagari" in ne_prompt
    assert "VedicReading" in ne_prompt


def test_fallback_synthesizer_openui_bilingual():
    fb = FallbackSynthesizer()
    birth_ctx = {
        "planets": [
            {
                "name": "Sun",
                "sign": "Leo",
                "house": 10,
                "degree": 14.32,
                "dignity": "own",
                "nakshatra": "Magha",
                "pada": 2,
                "retrograde": False,
            }
        ],
        "dashas": {
            "current_md": {
                "lord": "Jupiter",
                "start": "2020-01-01",
                "end": "2036-01-01",
            },
            "current_ad": {
                "lord": "Saturn",
                "start": "2024-01-01",
                "end": "2026-07-01",
            },
        },
    }
    ans_en = fb.synthesize(
        "Career outlook?",
        _sample_results(),
        birth_context=birth_ctx,
        language="en",
        ui_mode="openui",
    )
    assert ans_en.answer.startswith("root = VedicReading(")
    assert "GrahaCard(" in ans_en.answer
    assert "DashaTimeline(" in ans_en.answer
    assert "ScriptureQuote(" not in ans_en.answer
    assert "FollowUpChip(" in ans_en.answer

    ans_ne = fb.synthesize(
        "करियर कस्तो छ?",
        _sample_results(),
        birth_context=birth_ctx,
        language="ne",
        ui_mode="openui",
    )
    assert ans_ne.answer.startswith("root = VedicReading(")
    assert "ScriptureQuote(" not in ans_ne.answer


def test_openui_instructions_empty_results():
    out = build_openui_fallback("Test?", [], birth_context=None, language="en")
    assert out.startswith("root = VedicReading(")
    assert "No relevant scriptural references" in out
    assert "VedicReading" in get_openui_instructions("en")


def test_rag_ask_request_accepts_ui_mode():
    client = TestClient(app)
    # Invalid ui_mode must be rejected by Pydantic validation (422)
    resp = client.post(
        "/rag/ask",
        json={"question": "What does 10th house mean?", "ui_mode": "invalid_mode"},
    )
    assert resp.status_code == 422


def _sample_birth_ctx() -> dict:
    return {
        "planets": [
            {
                "name": "Sun",
                "sign": "Leo",
                "house": 10,
                "degree": 14.32,
                "dignity": "own",
                "nakshatra": "Magha",
                "pada": 2,
                "retrograde": False,
            }
        ],
        "dashas": {
            "current_md": {
                "lord": "Jupiter",
                "start": "2020-01-01",
                "end": "2036-01-01",
            },
            "current_ad": {
                "lord": "Saturn",
                "start": "2024-01-01",
                "end": "2026-07-01",
            },
        },
    }


def test_openui_wrong_placement_flagged_and_unsupported_citation_dropped(monkeypatch):
    synth = LLMSynthesizer(provider="openai", model="mock-model", api_key="test")
    bad_program = (
        'root = VedicReading("Career", "Sun is in Aries in the 4th house [99].", "Lahiri", [s1])\n'
        's1 = SectionBlock("Analysis", "Sun in Aries grants authority [99].", [g1])\n'
        'g1 = GrahaCard("Sun", "Aries", 4, "14.32°", "neutral", "Ashwini", false, "Sun is in Aries in the 4th house [99].")'
    )
    monkeypatch.setattr(synth, "_complete", lambda *a, **kw: bad_program)

    ans = synth.synthesize(
        "Career outlook?",
        _sample_results(),
        birth_context=_sample_birth_ctx(),
        language="en",
        ui_mode="openui",
    )
    assert ans.validation is not None
    assert ans.validation.valid is False
    assert len(ans.validation.flags) >= 1
    assert 99 in ans.validation.citations_dropped
    assert "[99]" not in ans.answer
    # Array reference syntax [s1] / [g1] must remain intact
    assert "[s1]" in ans.answer
    assert "[g1]" in ans.answer


def test_openui_correct_answer_passes_validation_cleanly(monkeypatch):
    synth = LLMSynthesizer(provider="openai", model="mock-model", api_key="test")
    good_program = (
        'root = VedicReading("Career", "Sun in the 10th house confers leadership, renown, and authority [1].", "Lahiri", [s1])\n'
        's1 = SectionBlock("Analysis", "Sun in Leo in the 10th house confers leadership and renown [1].", [g1])\n'
        'g1 = GrahaCard("Sun", "Leo", 10, "14.32°", "own", "Magha", false, "Sun in Leo in the 10th house.")'
    )
    monkeypatch.setattr(synth, "_complete", lambda *a, **kw: good_program)

    ans = synth.synthesize(
        "Career outlook?",
        _sample_results(),
        birth_context=_sample_birth_ctx(),
        language="en",
        ui_mode="openui",
    )
    assert ans.validation is not None
    assert ans.validation.valid is True
    assert ans.validation.flags == []
    assert "[1]" in ans.answer


def test_openui_malformed_output_falls_back_to_validated_path(monkeypatch):
    synth = LLMSynthesizer(provider="openai", model="mock-model", api_key="test")
    # Missing VedicReading root and unbalanced parens -> malformed OpenUI
    malformed = 'root = BrokenComponent("Sun is in Aries [99]."'
    monkeypatch.setattr(synth, "_complete", lambda *a, **kw: malformed)

    ans = synth.synthesize(
        "Career outlook?",
        _sample_results(),
        birth_context=_sample_birth_ctx(),
        language="en",
        ui_mode="openui",
    )
    assert ans.validation is not None
    assert 99 in ans.validation.citations_dropped
    assert "[99]" not in ans.answer


def test_openui_fallback_notice_non_stream_and_zero_token_stream(monkeypatch):
    synth = LLMSynthesizer(provider="openai", model="mock-model", api_key="test")

    def _boom(*_a, **_kw):
        raise RuntimeError("upstream timeout")

    monkeypatch.setattr(synth, "_complete", _boom)
    monkeypatch.setattr(synth, "_stream_openai", _boom)

    ans = synth.synthesize(
        "Career outlook?",
        _sample_results(),
        birth_context=_sample_birth_ctx(),
        language="en",
        ui_mode="openui",
    )
    assert ans.answer.startswith("root = VedicReading(")
    assert "service temporarily unavailable" in ans.answer
    assert "upstream timeout" in ans.answer

    streamed = "".join(
        synth.synthesize_stream(
            "Career outlook?",
            _sample_results(),
            birth_context=_sample_birth_ctx(),
            language="en",
            ui_mode="openui",
        )
    )
    assert streamed.startswith("root = VedicReading(")
    assert "service temporarily unavailable" in streamed
    assert "upstream timeout" in streamed

    # Partial-token stream still yields only interruption notice, no second fallback answer
    def _partial_stream(*_a, **_kw):
        yield 'root = VedicReading("Career", '
        raise RuntimeError("mid-stream drop")

    monkeypatch.setattr(synth, "_stream_openai", _partial_stream)
    partial_out = "".join(
        synth.synthesize_stream(
            "Career outlook?",
            _sample_results(),
            birth_context=_sample_birth_ctx(),
            language="en",
            ui_mode="openui",
        )
    )
    assert "stream interrupted" in partial_out
    assert "ScriptureQuote(" not in partial_out

