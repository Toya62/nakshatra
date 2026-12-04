"""Tests for OpenUI Lang prompt instructions, fallback serialization, and API routing."""

from __future__ import annotations

from fastapi.testclient import TestClient

from nakshatra.ai.corpus import CorpusChunk
from nakshatra.ai.openui import build_openui_fallback, get_openui_instructions
from nakshatra.ai.retrieval import SearchResult
from nakshatra.ai.synthesize import FallbackSynthesizer, get_system_prompt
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
            "current_md": "Jupiter",
            "current_ad": "Saturn",
            "current_md_start": "2020-01-01",
            "current_md_end": "2036-01-01",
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
    assert "ScriptureQuote(" in ans_en.answer
    assert "FollowUpChip(" in ans_en.answer

    ans_ne = fb.synthesize(
        "करियर कस्तो छ?",
        _sample_results(),
        birth_context=birth_ctx,
        language="ne",
        ui_mode="openui",
    )
    assert ans_ne.answer.startswith("root = VedicReading(")
    assert "शास्त्रीय" in ans_ne.answer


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
