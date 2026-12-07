"""Golden Accuracy Evaluation Suite (deterministic, zero live LLM calls).

Verifies intent routing (EN, Devanagari NE, Romanized NE), Chart Contract
completeness (D9, full Dashas, Shadbala, BAV/SAV), and output validation
across both markdown and OpenUI modes.
"""

from __future__ import annotations

import pytest

from nakshatra.ai.chart_context import format_chart_contract
from nakshatra.ai.corpus import CorpusChunk
from nakshatra.ai.prompts import ConsultationIntent, classify_intent
from nakshatra.ai.retrieval import SearchResult
from nakshatra.ai.synthesize import LLMSynthesizer
from nakshatra.core import BirthData, calculate_chart


def _golden_chart() -> dict:
    birth = BirthData(
        year=1995,
        month=5,
        day=15,
        hour=10,
        minute=30,
        second=0,
        latitude=27.7172,
        longitude=85.3240,
        timezone="Asia/Kathmandu",
    )
    return calculate_chart(birth).model_dump()


def _golden_refs() -> list[SearchResult]:
    return [
        SearchResult(
            chunk=CorpusChunk(
                id="bphs-golden-1",
                work="Brihat Parashara Hora Shastra",
                chapter="24",
                verse="10",
                text="Saturn and Jupiter dashas shape career stability and long-term dharma.",
                source_file="corpus/bphs.txt",
                char_start=0,
                char_end=70,
                tier="classical",
            ),
            score=0.95,
        )
    ]


@pytest.mark.parametrize(
    ("query", "expected_intent"),
    [
        ("When will my career improve?", ConsultationIntent.EVENT_PREDICTION),
        ("mero bibaha kahile hunchha?", ConsultationIntent.EVENT_PREDICTION),
        ("मेरो करियर र नोकरी कस्तो छ?", ConsultationIntent.CAREER_FINANCE),
        ("स्वास्थ्य र रोग बारे जानकारी दिनुहोस्", ConsultationIntent.HEALTH_WELLNESS),
        ("What are the remedies for Sade Sati?", ConsultationIntent.REMEDIAL),
        ("What is Gajakesari Yoga?", ConsultationIntent.CONCEPTUAL),
    ],
)
def test_golden_intent_routing_bilingual_and_romanized(query: str, expected_intent: ConsultationIntent):
    assert classify_intent(query) == expected_intent


def test_golden_chart_contract_has_depth_for_ai():
    chart_dict = _golden_chart()
    summary = format_chart_contract(chart_dict)
    for required in (
        "Lagna (Ascendant):",
        "Navamsha (D9):",
        "Dashamsha (D10):",
        "Shadbala",
        "Sarvashtakavarga",
        "Bhinnashtakavarga",
        "Full Mahadasha Timeline",
    ):
        assert required in summary


def test_golden_openui_and_markdown_validation_parity(monkeypatch):
    chart_dict = _golden_chart()
    refs = _golden_refs()
    synth = LLMSynthesizer(provider="openai", model="golden-mock", api_key="test")

    # Find actual Sun sign/house from calculated chart
    sun = next(p for p in chart_dict["planets"] if p["name"] == "Sun")
    wrong_house = 1 if sun["house"] != 1 else 7

    bad_md = f"Sun sits in house {wrong_house}, shaping career [99]."
    monkeypatch.setattr(synth, "_complete", lambda *a, **kw: bad_md)
    md_ans = synth.synthesize("Career?", refs, birth_context=chart_dict, ui_mode="markdown")
    assert md_ans.validation is not None
    assert md_ans.validation.valid is False
    assert 99 in md_ans.validation.citations_dropped

    bad_openui = (
        f'root = VedicReading("Career", "Sun sits in house {wrong_house} [99].", "Lahiri", [s1])\n'
        f's1 = SectionBlock("Placement", "Sun sits in house {wrong_house} [99].", [])'
    )
    monkeypatch.setattr(synth, "_complete", lambda *a, **kw: bad_openui)
    ui_ans = synth.synthesize("Career?", refs, birth_context=chart_dict, ui_mode="openui")
    assert ui_ans.validation is not None
    assert ui_ans.validation.valid is False
    assert 99 in ui_ans.validation.citations_dropped
    assert "[99]" not in ui_ans.answer


def test_golden_citations_and_stream_validation_parity(monkeypatch):
    from nakshatra.ai.corpus import CorpusChunk
    from nakshatra.ai.retrieval import SearchResult
    from nakshatra.ai.synthesize import validate_stream_output

    chart_dict = _golden_chart()
    refs = [
        _golden_refs()[0],
        SearchResult(
            chunk=CorpusChunk(
                chunk_id="phala-11-5",
                work="Phaladeepika",
                chapter="11",
                verse="5",
                text="Tenth house lordship and active Antardasha periods bring career advancement.",
                source_file="corpus/phala.txt",
                char_start=0,
                char_end=75,
                tier="classical",
            ),
            score=0.90,
        ),
    ]
    synth = LLMSynthesizer(provider="openai", model="golden-mock", api_key="test")

    sun = next(p for p in chart_dict["planets"] if p["name"] == "Sun")
    good_md = (
        f"Sun sits in {sun['sign']} in house {sun['house']}. "
        "Saturn and Jupiter dashas shape career stability and dharma [1]. "
        "Tenth house lordship and active Antardasha periods bring career advancement [2]."
    )
    monkeypatch.setattr(synth, "_complete", lambda *a, **kw: good_md)
    ans = synth.synthesize("Career?", refs, birth_context=chart_dict, ui_mode="markdown")
    assert ans.validation is not None
    assert ans.validation.valid is True
    assert len(ans.citations) == 2
    assert ans.citations[0].work == refs[0].chunk.work
    assert ans.citations[1].work == refs[1].chunk.work

    # Stream validation parity with non-stream synthesize
    stream_cleaned, stream_cits, stream_val = validate_stream_output(
        good_md, refs, birth_context=chart_dict, ui_mode="markdown"
    )
    assert stream_cleaned == ans.answer
    assert [c.work for c in stream_cits] == [c.work for c in ans.citations]
    assert stream_val.valid == ans.validation.valid

    # Out-of-range citation [99] dropped on stream path too
    bad_stream = (
        f"Sun sits in {sun['sign']} in house {sun['house']}, while Saturn and Jupiter dashas "
        "shape career stability [1] [99]."
    )
    bad_cleaned, bad_cits, bad_val = validate_stream_output(
        bad_stream, refs, birth_context=chart_dict, ui_mode="markdown"
    )
    assert 99 in bad_val.citations_dropped
    assert "[99]" not in bad_cleaned
    assert len(bad_cits) == 1


def test_consultation_english_only_enforced(monkeypatch):
    from fastapi.testclient import TestClient

    from nakshatra import api as api_mod

    captured_languages: list[str] = []

    def fake_ask(question, **kwargs):
        captured_languages.append(kwargs.get("language", ""))
        from nakshatra.ai.synthesize import Answer
        from nakshatra.ai.validate import ValidationResult

        return (
            Answer(
                question=question,
                answer="Your career outlook is grounded in your 10th house [1].",
                citations=[],
                model="golden-mock",
                validation=ValidationResult(
                    valid=True,
                    cleaned_answer="Your career outlook is grounded in your 10th house [1].",
                ),
            ),
            [],
        )

    monkeypatch.setattr(api_mod._rag_service, "ask", fake_ask)
    client = TestClient(api_mod.app)

    r1 = client.post("/rag/ask", json={"question": "मेरो करियर कस्तो छ?"})
    assert r1.status_code == 200, r1.text
    assert captured_languages[-1] == "en"
    assert not any("\u0900" <= ch <= "\u097F" for ch in r1.json()["data"]["answer"])

    r2 = client.post("/rag/ask", json={"question": "Career?", "language": "ne"})
    assert r2.status_code == 200, r2.text
    assert captured_languages[-1] == "en"

    # Also verify /rag/ask/stream forces language='en' on Devanagari input
    def fake_ask_stream(question, **kwargs):
        captured_languages.append(kwargs.get("language", ""))
        from nakshatra.ai.synthesize import FallbackSynthesizer

        return (
            iter(["Your career outlook is grounded in your 10th house."]),
            [],
            FallbackSynthesizer(),
        )

    monkeypatch.setattr(api_mod._rag_service, "ask_stream", fake_ask_stream)
    r3 = client.post("/rag/ask/stream", json={"question": "मेरो करियर कस्तो छ?"})
    assert r3.status_code == 200
    assert captured_languages[-1] == "en"
    assert "मेरो" not in r3.text


def test_phase3_retrieval_floor_and_embedding_config(monkeypatch):
    import numpy as np
    import pytest

    from nakshatra.ai.corpus import CorpusChunk
    from nakshatra.ai.embeddings import (
        DEFAULT_EMBEDDING_MODEL,
        EmbeddingStore,
        SentenceTransformerEmbedder,
        get_default_embedding_model,
    )
    from nakshatra.ai.service import RAGService

    assert DEFAULT_EMBEDDING_MODEL == "intfloat/multilingual-e5-base"
    monkeypatch.setenv("EMBEDDING_MODEL", "intfloat/multilingual-e5-large")
    assert get_default_embedding_model() == "intfloat/multilingual-e5-large"
    monkeypatch.delenv("EMBEDDING_MODEL", raising=False)
    assert get_default_embedding_model() == "intfloat/multilingual-e5-base"

    svc = RAGService()
    ret = svc.load("index")
    assert len(ret._store) == 7147
    assert ret._store._vectors.shape == (7147, 768)
    assert ret.search("xyzzy quux blargh flibbertigibbet", top_k=4) == []
    assert svc.retrieval_mode("index") == "hybrid"

    # B3: e5 query:/passage: prefixing + dimension mismatch guard
    seen_inputs: list[str] = []

    class DummyModel:
        def get_sentence_embedding_dimension(self):
            return 4

        def encode(self, texts, normalize_embeddings=True, show_progress_bar=False):
            seen_inputs.extend(texts)
            return np.ones((len(texts), 4), dtype=np.float32)

    embedder = SentenceTransformerEmbedder.__new__(SentenceTransformerEmbedder)
    embedder.model_name = "intfloat/multilingual-e5-base"
    embedder._model = DummyModel()

    chunk = CorpusChunk(
        chunk_id="c1",
        work="BPHS",
        chapter="1",
        verse="1",
        text="Tenth house governs career.",
        source_file="bphs.txt",
        char_start=0,
        char_end=27,
        tier="verse",
    )
    store = EmbeddingStore()
    store.build([chunk], embedder)
    embedder.embed_query("career")
    assert seen_inputs[0] == "passage: Tenth house governs career."
    assert seen_inputs[1] == "query: career"

    with pytest.raises(ValueError, match="dimension mismatch"):
        store.search_with_indices(np.ones(8, dtype=np.float32), top_k=1)


def test_phase4_20_question_set_and_hf_provider_fallback(monkeypatch):
    from nakshatra.ai.eval.runner import GOLDEN_EVAL_QUESTIONS
    from nakshatra.ai.service import _default_synthesizer

    assert len(GOLDEN_EVAL_QUESTIONS) == 21
    for q, expected_intent in GOLDEN_EVAL_QUESTIONS:
        assert classify_intent(q) == expected_intent

    for var in (
        "AI_PROVIDER",
        "OPENAI_BASE_URL",
        "OPENAI_API_KEY",
        "GOOGLE_API_KEY",
        "GEMINI_API_KEY",
        "HF_API_KEY",
        "USE_OLLAMA",
        "OLLAMA_HOST",
        "OLLAMA_MODEL",
    ):
        monkeypatch.delenv(var, raising=False)

    monkeypatch.setenv("AI_PROVIDER", "huggingface")
    monkeypatch.setenv("HF_API_KEY", "hf_test_key")
    synth = _default_synthesizer()
    assert isinstance(synth, LLMSynthesizer)
    assert synth.model == "Qwen/Qwen2.5-72B-Instruct"

    # Removing HF_API_KEY degrades gracefully to FallbackSynthesizer
    monkeypatch.delenv("HF_API_KEY", raising=False)
    fb = _default_synthesizer()
    assert fb.__class__.__name__ == "FallbackSynthesizer"


def test_phase5_current_period_first_and_invented_date_flagged(monkeypatch):
    from nakshatra.ai.synthesize import build_prompt

    chart_dict = _golden_chart()
    refs = _golden_refs()

    career_prompt = build_prompt(
        "What does my Saturn period mean for my career?",
        refs,
        birth_context=chart_dict,
    )
    marriage_prompt = build_prompt(
        "What does my 7th house say about my spouse?",
        refs,
        birth_context=chart_dict,
    )
    assert "CURRENT RUNNING PERIOD (LEAD WITH THIS)" in career_prompt
    assert "Mahadasha=" in career_prompt
    assert "Antardasha=" in career_prompt
    assert career_prompt != marriage_prompt

    synth = LLMSynthesizer(provider="openai", model="golden-mock", api_key="test")
    # Stubbed answer that invents an out-of-tree date window (e.g. 2099-01-01)
    invented = (
        "Your Mars Mahadasha runs from 2099-01-01 to 2099-12-31, bringing career shifts [1]."
    )
    monkeypatch.setattr(synth, "_complete", lambda *a, **kw: invented)
    ans = synth.synthesize(
        "What does my Saturn period mean for my career?",
        refs,
        birth_context=chart_dict,
        ui_mode="markdown",
    )
    assert ans.validation is not None
    assert ans.validation.valid is False
    assert any(f.kind in ("date_mismatch", "dasha_mismatch") for f in ans.validation.flags)
    # M4: invented-date sentences are removed from cleaned_answer, not just flagged.
    assert "2099-01-01" not in ans.validation.cleaned_answer
    assert "2099-12-31" not in ans.validation.cleaned_answer
    assert any("2099-01-01" in d for d in ans.validation.dates_removed)
    assert any("2099-12-31" in d for d in ans.validation.dates_removed)


def test_phase6_session_memory_and_history_cap(monkeypatch):
    from fastapi.testclient import TestClient

    from nakshatra import api as api_mod
    from nakshatra.ai.synthesize import (
        PROMPT_TOKEN_BUDGET,
        Answer,
        build_prompt,
        estimate_prompt_tokens,
    )
    from nakshatra.ai.validate import ValidationResult

    captured_histories: list[list[dict]] = []

    def fake_ask(question, **kwargs):
        captured_histories.append(list(kwargs.get("chat_history") or []))
        ans_text = f"Answering '{question}' grounded in your chart [1]."
        return (
            Answer(
                question=question,
                answer=ans_text,
                citations=[],
                model="golden-mock",
                validation=ValidationResult(valid=True, cleaned_answer=ans_text),
            ),
            [],
        )

    monkeypatch.setattr(api_mod._rag_service, "ask", fake_ask)
    client = TestClient(api_mod.app)

    birth_a = {
        "year": 1995,
        "month": 5,
        "day": 15,
        "hour": 10,
        "minute": 30,
        "latitude": 27.7172,
        "longitude": 85.324,
        "timezone": "Asia/Kathmandu",
    }
    birth_b = {**birth_a, "year": 1996}

    r1 = client.post(
        "/rag/ask",
        json={"question": "How is my career?", "birth": birth_a, "session_id": "sess-p6"},
    )
    assert r1.status_code == 200
    assert captured_histories[-1] == []

    # Follow-up with no client chat_history still receives Turn 1 from server memory
    r2 = client.post(
        "/rag/ask",
        json={"question": "and what about next year?", "birth": birth_a, "session_id": "sess-p6"},
    )
    assert r2.status_code == 200
    assert len(captured_histories[-1]) == 2
    assert captured_histories[-1][0]["content"] == "How is my career?"

    # Changed birth chart resets session memory
    r3 = client.post(
        "/rag/ask",
        json={"question": "New chart question", "birth": birth_b, "session_id": "sess-p6"},
    )
    assert r3.status_code == 200
    assert captured_histories[-1] == []

    # Long conversation history is capped and never crowds out chart contract
    huge_history = [
        {"role": "user" if i % 2 == 0 else "assistant", "content": f"Turn {i} " + ("x" * 600)}
        for i in range(40)
    ]
    bounded = build_prompt(
        "Career?",
        _golden_refs(),
        birth_context=_golden_chart(),
        chat_history=huge_history,
    )
    assert "Lagna (Ascendant):" in bounded
    assert estimate_prompt_tokens(bounded) <= PROMPT_TOKEN_BUDGET


def test_phase7_proactive_endpoints():
    from fastapi.testclient import TestClient

    from nakshatra import api as api_mod

    client = TestClient(api_mod.app)
    birth = {
        "year": 1995,
        "month": 5,
        "day": 15,
        "hour": 10,
        "minute": 30,
        "latitude": 27.7172,
        "longitude": 85.324,
        "timezone": "Asia/Kathmandu",
    }

    import uuid as _uuid
    _alert_sid = f"p7-{_uuid.uuid4().hex[:8]}"
    r_alerts = client.post("/ai/alerts", json={"birth": birth, "session_id": _alert_sid})
    assert r_alerts.status_code == 200
    data = r_alerts.json()["data"]
    alerts = data["alerts"]
    assert len(alerts) >= 1
    assert any(a["kind"] == "this_week" for a in alerts)
    # M9: first check for a session reports no previous state (no false change).
    assert data.get("baseline_known") is False
    assert any(a["kind"] == "current_state" for a in alerts)
    assert "chart_hash" in data and "snapshot" in data
    # M9: second identical check has no current_state card and no false changes.
    r2 = client.post("/ai/alerts", json={"birth": birth, "session_id": _alert_sid})
    assert r2.status_code == 200
    alerts2 = r2.json()["data"]["alerts"]
    assert r2.json()["data"]["baseline_known"] is True
    assert all(a["kind"] == "this_week" for a in alerts2)
    # M9: acknowledge returns success for a valid session/snapshot.
    r3 = client.post(
        "/ai/alerts/acknowledge",
        json={"session_id": _alert_sid, "chart_hash": data["chart_hash"], "snapshot": data["snapshot"]},
    )
    assert r3.status_code == 200
    assert r3.json()["success"] is True

    r_rem = client.post("/ai/remedy-plan", json={"birth": birth, "session_id": "p7-sess"})
    assert r_rem.status_code == 200
    rem_data = r_rem.json()["data"]
    assert rem_data["start_date"]
    assert rem_data["end_date"]
    # M6: duration is computed from the actual dates, not hardcoded 43.
    from datetime import date as _date
    _s = _date.fromisoformat(rem_data["start_date"])
    _e = _date.fromisoformat(rem_data["end_date"])
    assert rem_data["duration_days"] == (_e - _s).days + 1
    assert rem_data["explanation"] and rem_data["explanation_source"] in ("llm", "template")
    if rem_data["steps"]:
        for step in rem_data["steps"]:
            assert "planet" in step and "action" in step and "seva" in step and "frequency" in step
            _ss = _date.fromisoformat(step["start_date"])
            _se = _date.fromisoformat(step["end_date"])
            assert step["duration_days"] == (_se - _ss).days + 1
    # M6: the saved plan is retrievable by session id.
    q = (
        f"session_id=p7-sess&year={birth['year']}&month={birth['month']}&day={birth['day']}"
        f"&hour={birth['hour']}&minute={birth['minute']}&latitude={birth['latitude']}"
        f"&longitude={birth['longitude']}&timezone={birth['timezone']}"
    )
    r_saved = client.get(f"/ai/remedy-plan?{q}")
    assert r_saved.status_code == 200
    assert r_saved.json()["success"] is True
    assert r_saved.json()["data"]["start_date"] == rem_data["start_date"]

    r_muh = client.post(
        "/ai/muhurtha-finder",
        json={"event_type": "business start", "start_date": "2026-12-10", "days": 5, "birth": birth},
    )
    assert r_muh.status_code == 200
    muh_data = r_muh.json()["data"]
    top_windows = muh_data["top_windows"]
    assert len(top_windows) == 3
    # M7: three sampled windows per day, Tara Bala computed, event type scored.
    assert muh_data["windows_evaluated"] == 15
    for w in top_windows:
        assert w["time"] and w["tara_bala"] and w["tara_bala"] != "Unknown"
        assert w["event_suitable"] in (True, False)
    assert muh_data["trade_off_explanation"] and muh_data["explanation_source"] in ("llm", "template")
    # M7: an unknown event type is not scored as suitable or unsuitable.
    r_unknown = client.post(
        "/ai/muhurtha-finder",
        json={"event_type": "xyzzy", "start_date": "2026-12-10", "days": 5, "birth": birth},
    )
    assert r_unknown.status_code == 200
    for w in r_unknown.json()["data"]["top_windows"]:
        assert w["event_suitable"] is None

    groom = {**birth, "year": 1994, "month": 8, "day": 20}
    r_compat = client.post("/ai/compatibility-explain", json={"bride": birth, "groom": groom})
    assert r_compat.status_code == 200
    compat_data = r_compat.json()["data"]
    assert "total_score" in compat_data
    assert f"{compat_data['total_score']}/36" in compat_data["summary"]
    # M8: the explanation reports the engine verdict, not a template guess.
    assert "ai_explanation" in compat_data and compat_data["explanation_source"] in ("llm", "template")
    # M8: matched kootas must agree with the engine is_favorable flags.
    r_match = client.post("/match/compatibility", json={"bride": birth, "groom": groom})
    assert r_match.status_code == 200
    ak = r_match.json()["data"]["ashtakoota"]
    expected = {
        k["name"]
        for k in (ak["varna"], ak["vashya"], ak["tara"], ak["yoni"],
                  ak["graha_maitri"], ak["gana"], ak["bhakoot"], ak["nadi"])
        if k["is_favorable"]
    }
    matched_names = {s.split(" (")[0] for s in compat_data["matched_kootas"]}
    assert matched_names == expected


def test_phase8_ci_gates_and_pii_free_logging(monkeypatch, caplog):
    import json
    import logging
    from pathlib import Path

    from fastapi.testclient import TestClient

    from nakshatra import api as api_mod
    from nakshatra.ai.synthesize import Answer
    from nakshatra.ai.validate import ValidationResult

    synth_src = Path("nakshatra/ai/synthesize.py").read_text(encoding="utf-8")
    assert "validation=None" not in synth_src

    manifest = json.loads(Path("index/manifest.json").read_text(encoding="utf-8"))
    assert manifest["total_chunks"] == 7147
    assert manifest["embedding_model"] == "intfloat/multilingual-e5-base"
    assert Path("docs/ai-deploy-checklist.md").is_file()

    def fake_ask(question, **kwargs):
        return (
            Answer(
                question=question,
                answer="Career outlook is grounded in your 10th house.",
                citations=[],
                model="golden-mock",
                validation=ValidationResult(valid=True, cleaned_answer="Career outlook is grounded in your 10th house."),
            ),
            [],
        )

    monkeypatch.setattr(api_mod._rag_service, "ask", fake_ask)
    client = TestClient(api_mod.app)
    secret_question = "UNIQUE_PII_MARKER_1995_KATHMANDU"
    with caplog.at_level(logging.INFO, logger="nakshatra.ai.observability"):
        res = client.post("/rag/ask", json={"question": secret_question})
    assert res.status_code == 200, res.text
    assert len(caplog.records) >= 1
    log_text = "\n".join(r.getMessage() for r in caplog.records)
    assert "model=golden-mock" in log_text
    assert "latency_ms=" in log_text
    assert secret_question not in log_text


def test_chained_synthesizer_failover(monkeypatch):
    from nakshatra.ai.service import ChainedSynthesizer

    p1 = LLMSynthesizer(provider="openai", model="nakshatra-combo", base_url="http://localhost:20128/v1", api_key="k1")
    p2 = LLMSynthesizer(provider="openai", model="ag/gemini-3.8-flash", base_url="http://localhost:20128/v1", api_key="k2")

    def fail_stream(*a, **kw):
        raise ConnectionError("primary down")
        yield ""

    monkeypatch.setattr(p1, "_complete", lambda *a, **kw: (_ for _ in ()).throw(ConnectionError("primary down")))
    monkeypatch.setattr(p1, "synthesize_stream", fail_stream)
    monkeypatch.setattr(p2, "_complete", lambda *a, **kw: "Your 10th house Sun supports leadership [1].")
    monkeypatch.setattr(p2, "synthesize_stream", lambda *a, **kw: iter(["Your 10th house Sun ", "supports leadership [1]."]))

    chained = ChainedSynthesizer([p1, p2])
    ans = chained.synthesize("Career?", _golden_refs())
    assert ans.model == "ag/gemini-3.8-flash"
    assert "leadership" in ans.answer

    tokens = list(chained.synthesize_stream("Career?", _golden_refs()))
    assert "".join(tokens) == "Your 10th house Sun supports leadership [1]."
    assert chained.model == "ag/gemini-3.8-flash"


# ---------------------------------------------------------------------------
# One-commit fix tests (FIXLIST-AI-CONSULTATION-2026-12-07)
# ---------------------------------------------------------------------------


def test_fix_m1_hf_key_alone_does_not_engage_huggingface(monkeypatch):
    """M1: HF engages only on AI_PROVIDER=huggingface, never on key presence."""
    import os

    from nakshatra.ai.service import _default_synthesizer

    for var in (
        "AI_PROVIDER", "OPENAI_BASE_URL", "OPENAI_API_KEY", "OPENAI_MODEL",
        "GOOGLE_API_KEY", "GEMINI_API_KEY", "HF_API_KEY", "OLLAMA_HOST",
    ):
        monkeypatch.delenv(var, raising=False)
    # Both keys set, no AI_PROVIDER: HF must not be selected.
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-openai")
    monkeypatch.setenv("HF_API_KEY", "hf-test-key")
    synth = _default_synthesizer()
    assert getattr(synth, "provider", None) == "openai"
    assert synth.model == "gpt-4o-mini"
    # With a 9router base URL the router provider is selected (single, not chained) and HF is skipped.
    monkeypatch.setenv("OPENAI_BASE_URL", "https://api.9router.example/v1")
    router_synth = _default_synthesizer()
    assert router_synth.__class__.__name__ == "LLMSynthesizer"
    assert getattr(router_synth, "provider", None) == "openai"
    # Explicit opt-in still works: HF model and base_url are used.
    monkeypatch.setenv("AI_PROVIDER", "huggingface")
    hf_synth = _default_synthesizer()
    assert hf_synth.model == os.environ.get("HF_MODEL", "Qwen/Qwen2.5-72B-Instruct")
    assert hf_synth._base_url == os.environ.get("HF_BASE_URL", "https://router.huggingface.co/v1")


def test_fix_m3_date_accuracy_zero_without_validation():
    """M3: a candidate with no validation must score 0.0 date accuracy, not 1.0."""
    from nakshatra.ai.eval.runner import GOLDEN_EVAL_QUESTIONS, CandidateConfig, evaluate_candidate
    from nakshatra.ai.synthesize import Answer

    class NoValidationSynth:
        def synthesize(self, question, results, **kwargs):
            return Answer(question=question, answer="Career looks steady.", citations=[], model="stub", validation=None)

    cand = CandidateConfig(name="stub", provider="openai", model="stub", api_key_env="X_MISSING")
    summary = evaluate_candidate(
        cand, NoValidationSynth(), GOLDEN_EVAL_QUESTIONS[:2], lambda q: _golden_refs(), birth_context=_golden_chart()
    )
    assert summary.avg_date_accuracy == 0.0


def test_fix_m5_career_answer_names_saturn_antardasha():
    """M5: the career answer must name the running Antardasha lord and window.

    The prompt must carry the running-period block, and the eval runner's
    dasha-focus rule (running MD/AD lord mentioned) must pass for an answer
    that names Saturn and fail for one that mentions neither.
    """
    from nakshatra.ai.eval.runner import _extract_running_dasha_lords
    from nakshatra.ai.synthesize import build_prompt

    chart_dict = _golden_chart()
    refs = _golden_refs()
    ad = chart_dict["dashas"]["current_ad"]
    md = chart_dict["dashas"]["current_md"]
    assert ad and md, "Golden chart has no running dasha"
    career_prompt = build_prompt(
        "What does my Saturn period mean for my career?",
        refs,
        birth_context=chart_dict,
    )
    assert "CURRENT RUNNING PERIOD (LEAD WITH THIS)" in career_prompt
    assert f"Antardasha={ad['lord']}" in career_prompt
    assert ad["start"] in career_prompt and ad["end"] in career_prompt

    lords = _extract_running_dasha_lords(chart_dict)

    def dasha_focused(answer: str) -> bool:
        low = answer.lower()
        return any(lord.lower() in low for lord in lords)

    good = f"Your {ad['lord']} Antardasha runs from {ad['start']} to {ad['end']} with {md['lord']} Mahadasha."
    assert dasha_focused(good)
    bad = "Your career will improve soon through steady effort and good timing."
    assert not dasha_focused(bad)


def test_fix_s2_dense_floor_isolated():
    """S2: the e5 dense floor alone must exclude a chunk below 0.837.

    BM25 cannot match (no lexical overlap with the expanded query), so only
    the dense channel can admit a chunk. A chunk at 0.90 cosine is admitted;
    a chunk at 0.80 is not. With the floor at 0.0 both are admitted, which
    proves the floor (not BM25) is doing the exclusion.
    """
    import numpy as np

    from nakshatra.ai.embeddings import BaseEmbedder, EmbeddingStore
    from nakshatra.ai.retrieval import HybridRetriever

    class FloorProbeEmbedder(BaseEmbedder):
        @property
        def dim(self) -> int:
            return 4

        def embed(self, texts: list[str]) -> np.ndarray:
            out = []
            for t in texts:
                if "TARGET-ABOVE" in t:
                    out.append([0.90, 0.4359, 0.0, 0.0])
                elif "TARGET-BELOW" in t:
                    out.append([0.80, 0.60, 0.0, 0.0])
                else:
                    out.append([0.0, 0.0, 1.0, 0.0])
            return np.array(out, dtype=np.float32)

        def embed_query(self, text: str) -> np.ndarray:
            return np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32)

    embedder = FloorProbeEmbedder()
    chunks = [
        CorpusChunk(
            chunk_id="filler",
            work="Filler",
            chapter="1",
            verse="1",
            text="The river flows quietly through the valley in spring.",
            source_file="filler.txt",
            char_start=0,
            char_end=10,
            tier="classical",
        )
    ] * 2998 + [
        CorpusChunk(
            chunk_id="above",
            work="Filler",
            chapter="1",
            verse="2",
            text="TARGET-ABOVE The artisan shapes clay on the wheel each morning.",
            source_file="filler.txt",
            char_start=0,
            char_end=10,
            tier="classical",
        ),
        CorpusChunk(
            chunk_id="below",
            work="Filler",
            chapter="1",
            verse="3",
            text="TARGET-BELOW The gardener tends the roses beside the old stone wall.",
            source_file="filler.txt",
            char_start=0,
            char_end=10,
            tier="classical",
        ),
    ]
    store = EmbeddingStore()
    store.build(chunks, embedder)
    assert len(store) == 3000
    retriever = HybridRetriever(store, embedder=embedder)
    results = retriever.search("career", top_k=5)
    texts = [r.chunk.text for r in results]
    assert any("TARGET-ABOVE" in t for t in texts)
    assert not any("TARGET-BELOW" in t for t in texts)
    # With the floor off, the below-floor chunk is admitted.
    retriever_open = HybridRetriever(store, embedder=embedder, dense_floor=0.0)
    results_open = retriever_open.search("career", top_k=5)
    texts_open = [r.chunk.text for r in results_open]
    assert any("TARGET-BELOW" in t for t in texts_open)


def test_fix_s5_generic_filler_divergence():
    """S5: two different questions must not get near-identical answers."""
    from nakshatra.ai.eval.runner import answer_divergence, generic_filler_rate

    generic = "Your chart shows strong energies. Stay patient and work hard."
    assert generic_filler_rate([generic, generic, generic]) == 1.0
    distinct = [
        "Saturn Antardasha with Mercury Mahadasha brings slow career growth [1].",
        "Venus in the 7th house blesses marriage with a kind spouse [1].",
        "Sade Sati remedies: serve the poor on Saturdays and recite Shani mantra [1].",
    ]
    assert generic_filler_rate(distinct) == 0.0
    assert answer_divergence(distinct[0], distinct[1]) > 0.5
    assert answer_divergence(generic, generic) == 0.0


def test_fix_s3_retrieval_mode_not_loaded(monkeypatch):
    """S3: a never-loaded index reports 'not-loaded', not 'bm25-only'."""
    from nakshatra.ai.service import RAGService

    svc = RAGService()
    assert svc.retrieval_mode("index") == "not-loaded"
    svc.load("index")
    assert svc.retrieval_mode("index") == "hybrid"


def test_fix_s6_stream_stores_turn_for_follow_up(monkeypatch):
    """S6: a completed stream turn is stored, so the follow-up sees it.

    Abort mid-stream cannot be simulated cleanly through TestClient, so this
    covers the success path; the finally-block in /rag/ask/stream handles
    the partial-text case.
    """
    from fastapi.testclient import TestClient

    from nakshatra import api as api_mod
    from nakshatra.ai.synthesize import Answer, LLMSynthesizer
    from nakshatra.ai.validate import ValidationResult

    captured_histories: list[list[dict]] = []

    def fake_ask(question, **kwargs):
        captured_histories.append(list(kwargs.get("chat_history") or []))
        ans_text = f"Answering '{question}' grounded in your chart [1]."
        return (
            Answer(
                question=question,
                answer=ans_text,
                citations=[],
                model="golden-mock",
                validation=ValidationResult(valid=True, cleaned_answer=ans_text),
            ),
            [],
        )

    def fake_ask_stream(question, **kwargs):
        captured_histories.append(list(kwargs.get("chat_history") or []))
        tokens = iter(["Streamed ", "answer [1]."])
        synth = LLMSynthesizer(provider="openai", model="golden-mock", api_key="test")
        return tokens, [], synth

    monkeypatch.setattr(api_mod._rag_service, "ask", fake_ask)
    monkeypatch.setattr(api_mod._rag_service, "ask_stream", fake_ask_stream)
    client = TestClient(api_mod.app)
    birth = {
        "year": 1995, "month": 5, "day": 15, "hour": 10, "minute": 30,
        "latitude": 27.7172, "longitude": 85.324, "timezone": "Asia/Kathmandu",
    }
    r1 = client.post(
        "/rag/ask/stream",
        json={"question": "How is my career?", "birth": birth, "session_id": "sess-p6-stream"},
    )
    assert r1.status_code == 200
    assert "Streamed" in r1.text
    assert '"type": "done"' in r1.text
    r2 = client.post(
        "/rag/ask",
        json={"question": "and next year?", "birth": birth, "session_id": "sess-p6-stream"},
    )
    assert r2.status_code == 200
    assert len(captured_histories[-1]) == 2
    assert captured_histories[-1][0]["content"] == "How is my career?"
    assert "Streamed" in captured_histories[-1][1]["content"]


def test_fix_s6_chart_hash_tolerates_null_coordinates():
    """S6: compute_chart_hash must not raise on None latitude/longitude."""
    from nakshatra.ai.memory import compute_chart_hash

    h = compute_chart_hash({"birth_data": {"year": 1995, "latitude": None, "longitude": None}})
    assert isinstance(h, str) and h
