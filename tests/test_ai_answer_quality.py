"""Regression tests for consultation answer quality and slow free-AI streaming.

Covers the live-answer issues found on 2026-12-26:
- validator false positives (lowercase ascendant, Lagna lord, transit wording)
- OpenUI text extraction and cleanup (empty follow-up chips, category labels)
- malformed OpenUI stream output replaced by a safe deterministic program
- clean chart-factor retrieval (no conditional curse or palmistry chunks)
- SSE keepalive comments while the shared free AI is still thinking
"""

from __future__ import annotations

from types import SimpleNamespace

from fastapi.testclient import TestClient

import nakshatra.api as api
from nakshatra.ai.openui import (
    drop_empty_followups,
    extract_openui_text,
    is_valid_openui_program,
    strip_bad_sentences_from_openui,
)
from nakshatra.ai.retrieval import _is_clean_placement_rule
from nakshatra.ai.synthesize import validate_stream_output
from nakshatra.ai.validate import sentence_key, validate_answer

MINI_CTX = {
    "ascendant": {"sign": "Virgo"},
    "planets": [
        {"name": "Mercury", "house": 8, "sign": "Aries", "nakshatra": "Bharani",
         "degree_in_sign": 14.32, "retrograde": True},
    ],
    "dashas": {
        "current_md": {"lord": "Rahu", "start": "2011-01-25", "end": "2029-01-25"},
    },
}


def test_lowercase_ascendant_is_not_attributed_to_mercury():
    result = validate_answer(
        "Your birth chart features a Virgo ascendant with Mercury ruling both the "
        "first and tenth houses, though Mercury sits in the eighth house in Aries.",
        MINI_CTX,
        [],
    )
    assert result.valid, [f.message for f in result.flags]
    assert "Virgo ascendant" in result.cleaned_answer


def test_lagna_lord_phrase_is_not_a_lagna_house_claim():
    result = validate_answer(
        "Acts as Lagna and 10th lord, placed in the 8th house to guide deep research.",
        MINI_CTX,
        [],
    )
    assert not any(f.message.startswith("Lagna ") for f in result.flags), [
        f.message for f in result.flags
    ]


def test_transit_sentence_is_not_checked_as_natal_placement():
    result = validate_answer(
        "Jupiter transits Cancer in January 2027 and supports career growth.",
        MINI_CTX,
        [],
    )
    assert not any(f.kind == "placement_mismatch" for f in result.flags), [
        f.message for f in result.flags
    ]


def test_openui_extract_skips_followup_and_yoga_category():
    program = (
        'root = VedicReading("T", "S", null, [s1, y1, f1])\n'
        's1 = SectionBlock("H", "Mercury sits in the eighth house in Aries.", [])\n'
        'y1 = YogaBadge("Amala Yoga", "Raja Yoga", "auspicious", "BPHS", "Jupiter in the tenth house.")\n'
        'f1 = FollowUpChip("How will the Jupiter transit into Cancer affect my career?")'
    )
    text = extract_openui_text(program)
    assert text is not None
    assert "Raja Yoga" not in text
    assert "Jupiter transit into Cancer" not in text
    assert "eighth house in Aries" in text


def test_followup_question_survives_bad_sentence_cleanup():
    program = (
        'root = VedicReading("T", "S", null, [s1, f1])\n'
        's1 = SectionBlock("H", "Jupiter transits Cancer in January 2027.", [])\n'
        'f1 = FollowUpChip("How will the Jupiter transit into Cancer in January 2027 influence my career?")'
    )
    cleaned = strip_bad_sentences_from_openui(
        program, {sentence_key("Jupiter is in Cancer.")}, sentence_key
    )
    assert 'FollowUpChip("How will the Jupiter transit into Cancer' in cleaned
    assert "FollowUpChip(\"\")" not in cleaned


def test_empty_followup_chip_is_removed_from_root():
    program = (
        'root = VedicReading("T", "S", null, [s1, f1])\n'
        's1 = SectionBlock("H", "P", [])\n'
        'f1 = FollowUpChip("")'
    )
    assert drop_empty_followups(program) == (
        'root = VedicReading("T", "S", null, [s1])\n'
        's1 = SectionBlock("H", "P", [])'
    )


def test_malformed_openui_stream_returns_valid_fallback_program():
    raw = 'root = VedicReading("Career", "Cut off'
    cleaned, citations, validation = validate_stream_output(
        raw, [], None, ui_mode="openui", question="Career?", language="en"
    )
    assert is_valid_openui_program(cleaned)
    assert "root = VedicReading(" in cleaned
    assert any(f.kind == "format_error" for f in validation.flags)
    assert validation.cleaned_answer == cleaned


def test_in_range_citation_is_kept_without_source_check():
    """There is no automated source check; only invented markers are dropped."""
    ref = SimpleNamespace(chunk=SimpleNamespace(text="Hamsa Yoga needs Jupiter in a Kendra."))
    result = validate_answer(
        "Mars sits in the 6th house and gives strong rivals [1]. See also [9].",
        MINI_CTX,
        [ref],
    )
    assert "[1]" in result.cleaned_answer
    assert "[9]" not in result.cleaned_answer
    assert result.citations_kept == [1]
    assert result.citations_dropped == [9]
    assert {f.kind for f in result.flags} == {"citation_out_of_range"}


def test_clean_placement_rule_rejects_conditional_and_palmistry_chunks():
    curse = (
        "There will be no male issue due to the curse of a serpent if at birth - "
        "(1) Rahu is in the 5th house aspected by Mars."
    )
    palmistry = (
        "Rahu will be in 2nd House of natal chart. Moon will be in 4th House."
    )
    compendium = (
        "Moon in 1st house gives grace. Moon in 2nd house gives wealth. "
        "Moon in 3rd house gives courage. Moon in 4th house gives comfort."
    )
    clean = "Moon in the 5th House (Putra Bhava). Sharp intuitive intelligence."
    assert _is_clean_placement_rule(curse, "Rahu", 5) is False
    assert _is_clean_placement_rule(palmistry, "Rahu", 2) is False
    assert _is_clean_placement_rule(compendium, "Moon", 2) is False
    assert _is_clean_placement_rule(clean, "Moon", 5) is True


def test_stream_sends_keepalive_while_ai_is_thinking(monkeypatch):
    import time

    def _slow_stream():
        time.sleep(0.12)
        yield "Hello from the free AI."

    synth = SimpleNamespace(
        model="test-model",
        provider="test",
        fallback_used=False,
        pop_fallback_notice=lambda: None,
    )
    monkeypatch.setattr(
        api._rag_service,
        "ask_stream",
        lambda *a, **kw: (_slow_stream(), [], synth),
    )
    monkeypatch.setenv("AI_STREAM_KEEPALIVE_SEC", "0.03")
    client = TestClient(api.app)
    resp = client.post(
        "/rag/ask/stream",
        json={"question": "Career?", "top_k": 1, "index_dir": "index"},
        headers={"x-forwarded-for": "10.99.0.1"},
    )
    assert resp.status_code == 200
    body = resp.text
    assert ": keepalive" in body
    assert "Hello from the free AI." in body
    assert '"type": "done"' in body
