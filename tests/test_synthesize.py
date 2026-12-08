"""
Tests for LLM synthesis: prompt building, citation extraction,
and synthesizer providers.
"""

from __future__ import annotations

import importlib.util
import os

import pytest

from nakshatra.ai.corpus import CorpusChunk
from nakshatra.ai.retrieval import SearchResult
from nakshatra.ai.synthesize import (
    ConsultationIntent,
    FallbackSynthesizer,
    LLMSynthesizer,
    _format_birth_summary,
    build_prompt,
    classify_intent,
    extract_citations,
)


def _module_available(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except ImportError:
        return False


def _chunk(
    work: str = "BPHS",
    chapter: str = "1",
    verse: str = "1",
    text: str = "The Sun in the first house.",
) -> CorpusChunk:
    return CorpusChunk(
        work=work,
        chapter=chapter,
        verse=verse,
        text=text,
        topics=["Sun"],
        source_file="test.txt",
        char_start=0,
        char_end=len(text),
        tier="verse",
    )


def _result(
    verse: str = "1",
    text: str = "The Sun in the first house.",
    score: float = 0.9,
) -> SearchResult:
    return SearchResult(chunk=_chunk(verse=verse, text=text), score=score)


class TestBuildPrompt:
    """Consultation prompt assembly."""

    def test_contains_question_and_reference(self):
        prompt = build_prompt("What about my career?", [_result()])
        assert "Question: What about my career?" in prompt
        assert "[1] BPHS Chapter 1 Verse 1" in prompt
        assert "The Sun in the first house." in prompt

    def test_numbered_references(self):
        results = [_result(verse="1"), _result(verse="2", text="Moon text.")]
        prompt = build_prompt("Q", results)
        assert "[1] BPHS Chapter 1 Verse 1" in prompt
        assert "[2] BPHS Chapter 1 Verse 2" in prompt

    def test_birth_context_included(self):
        prompt = build_prompt(
            "Q",
            [_result()],
            birth_context={"ascendant": "Aries", "moon_sign": "Cancer"},
        )
        assert "Birth chart context:" in prompt
        assert '"ascendant": "Aries"' in prompt

    def test_no_birth_context_omitted(self):
        prompt = build_prompt("Q", [_result()])
        assert "Birth chart context" not in prompt

    def test_citation_instruction(self):
        prompt = build_prompt("Q", [_result()])
        assert "cite using [1], [2] markers" in prompt

    def test_verse_only_chunk_label(self):
        chunk = _chunk(chapter="", verse="12")
        prompt = build_prompt("Q", [SearchResult(chunk=chunk, score=1.0)])
        assert "[1] BPHS Verse 12" in prompt
        assert "Chapter" not in prompt

    def test_4_pillar_prediction_architecture_in_prompt(self):
        prompt = build_prompt("When will I get promoted?", [_result()])
        assert "CONSULTATION STYLE GUIDANCE" in prompt
        assert "active Mahadasha" in prompt
        assert "Cite retrieved classical verses with [1], [2]" in prompt

    def test_nepali_4_pillar_instruction_in_prompt(self):
        prompt = build_prompt("मेरो जागिर कहिले हुन्छ?", [_result()], language="ne")
        assert "सक्रिय महादशा, अन्तर्दशा" in prompt
        assert "[१], [२] जस्ता सन्दर्भ अङ्क वा सन्दर्भ सूची कहिल्यै नराख्नुहोस्" in prompt

    def test_lal_kitab_remedies_in_birth_summary(self):
        birth_context = {
            "remedies": {
                "afflicted_planets": [
                    {
                        "planet": "Saturn",
                        "house": 8,
                        "severity": "high",
                        "lal_kitab": {
                            "household_remedy": "Drop raw mustard oil in dirt",
                            "symbolic_action": "Float 8 almonds in river",
                            "forbidden_actions": ["Never drink alcohol", "Never tell lies"],
                            "creature_service": "Feed stray black dogs",
                        },
                    }
                ]
            }
        }
        prompt = build_prompt("Remedies?", [_result()], birth_context=birth_context)
        assert "Classical Lal Kitab 108 Upayas & Inviolable Precautions" in prompt
        assert "Saturn in House 8 [HIGH AFFLICTION]" in prompt
        assert "Float 8 almonds in river" in prompt
        assert "Feed stray black dogs" in prompt
        assert "Never drink alcohol" in prompt

    def test_natal_identity_architecture_in_prompt(self):
        prompt = build_prompt("tell me about myself", [_result()])
        assert "NATAL IDENTITY CONSULTATION GUIDANCE" in prompt
        assert "Lagna and Lagna lord" in prompt
        assert "Moon sign/Nakshatra/Pada" in prompt
        assert "Sun & Atmakaraka" in prompt
        assert "Do not invent job windows" in prompt

    def test_nepali_natal_identity_architecture_in_prompt(self):
        prompt = build_prompt("आफ्नो बारेमा भन्नुहोस्", [_result()], language="ne")
        assert "आत्म-स्वरूप तथा कुण्डली परिचय निर्देशन" in prompt
        assert "लग्न र लग्नेश" in prompt
        assert "चन्द्र र नक्षत्र" in prompt
        assert "सूर्य र आत्मकारक" in prompt

    def test_health_wellness_architecture_in_prompt(self):
        prompt = build_prompt("tell me about health prediction in future", [_result()])
        assert "HEALTH & WELLNESS CONSULTATION GUIDANCE" in prompt
        assert "Vata/Pitta/Kapha" in prompt
        assert "1st/6th/8th/12th houses" in prompt
        assert "Preparation & Application Window" not in prompt
        assert "daytime-only 43-day regimen" in prompt
        assert "not medical diagnosis" in prompt

    def test_nepali_health_wellness_architecture_in_prompt(self):
        prompt = build_prompt("मेरो स्वास्थ्य कस्तो रहला?", [_result()], language="ne")
        assert "स्वास्थ्य तथा कल्याण परामर्श निर्देशन" in prompt
        assert "वात/पित्त/कफ" in prompt
        assert "४३ दिने स्वास्थ्य दिनचर्या" in prompt
        assert "Preparation & Application Window" not in prompt


class TestIntentClassification:
    """Astrological consultation intent classification."""

    def test_natal_identity_intents(self):
        queries = [
            "tell me about myself",
            "who am I?",
            "what is my personality?",
            "what are my strengths and weaknesses?",
            "describe my character",
            "tell me about my chart",
            "what is my soul purpose?",
            "आफ्नो बारेमा भन्नुहोस्",
            "म को हुँ?",
            "मेरो स्वभाव कस्तो छ?",
        ]
        for q in queries:
            assert classify_intent(q) == ConsultationIntent.NATAL_IDENTITY, f"Failed for '{q}'"

    def test_event_prediction_intents(self):
        queries = [
            "When will I get promoted?",
            "when will I get a job?",
            "when will my finances improve?",
            "मेरो जागिर कहिले हुन्छ?",
            "विवाह कहिले हुन्छ?",
        ]
        for q in queries:
            assert classify_intent(q) == ConsultationIntent.EVENT_PREDICTION, f"Failed for '{q}'"

    def test_remedial_intents(self):
        queries = [
            "what remedies should I do for Saturn?",
            "lal kitab upaya for Rahu",
            "which gemstone should I wear?",
            "शान्ति पूजा र उपाय",
        ]
        for q in queries:
            assert classify_intent(q) == ConsultationIntent.REMEDIAL, f"Failed for '{q}'"

    def test_health_wellness_intents(self):
        queries = [
            "tell me about health prediction in future",
            "how is my physical health and wellness?",
            "what does my chart say about illness or disease?",
            "will I recover from sickness soon?",
            "tell me about my vitality and immunity",
            "मेरो स्वास्थ्य र दीर्घायु कस्तो रहला?",
            "रोग र उपचारको समय कहिले छ?",
        ]
        for q in queries:
            assert classify_intent(q) == ConsultationIntent.HEALTH_WELLNESS, f"Failed for '{q}'"

    def test_conceptual_intents(self):
        queries = [
            "what is Sade Sati?",
            "explain Gajakesari yoga",
            "meaning of Retrograde Mercury",
            "कालसर्प दोष भनेको के हो?",
        ]
        for q in queries:
            assert classify_intent(q) == ConsultationIntent.CONCEPTUAL, f"Failed for '{q}'"


class TestBirthSummaryEnrichment:
    """Enriched natal summary generation."""

    def test_lagna_lord_and_jaimini_karakas(self):
        chart_data = {
            "ascendant": {"sign": "Capricorn", "degree_in_sign": 21.0, "nakshatra": "Shravana", "pada": 4, "nakshatra_lord": "Moon"},
            "planets": [
                {"name": "Sun", "sign": "Virgo", "house": 9, "degree_in_sign": 27.7, "nakshatra": "Chitra", "pada": 2, "dignity": "neutral"},
                {"name": "Moon", "sign": "Gemini", "house": 6, "degree_in_sign": 13.2, "nakshatra": "Ardra", "pada": 2, "dignity": "neutral"},
                {"name": "Mars", "sign": "Scorpio", "house": 11, "degree_in_sign": 2.3, "nakshatra": "Vishakha", "pada": 4, "dignity": "own"},
                {"name": "Mercury", "sign": "Virgo", "house": 9, "degree_in_sign": 11.4, "nakshatra": "Hasta", "pada": 1, "dignity": "exalted"},
                {"name": "Jupiter", "sign": "Scorpio", "house": 11, "degree_in_sign": 19.1, "nakshatra": "Jyeshtha", "pada": 1, "dignity": "neutral"},
                {"name": "Venus", "sign": "Libra", "house": 10, "degree_in_sign": 12.5, "nakshatra": "Swati", "pada": 2, "dignity": "own"},
                {"name": "Saturn", "sign": "Aquarius", "house": 2, "degree_in_sign": 25.4, "nakshatra": "Purva Bhadrapada", "pada": 2, "retrograde": True, "dignity": "own"},
            ],
            "ashtakavarga": {
                "sarvashtakavarga": [26, 24, 33, 23, 28, 35, 21, 27, 29, 34, 30, 27]
            }
        }
        summary = _format_birth_summary(chart_data)
        assert "Lagna Lord Placement: Saturn sits in House 2 in Aquarius" in summary
        assert "Vitality & Health Signposts: Tanu Bhava (1st House - Constitution/Immunity): Capricorn" in summary
        assert "Roga Bhava (6th House - Acute Ailments/Agni): Gemini" in summary
        assert "Ayur Bhava (8th House - Longevity/Chronic Vulnerabilities): Leo" in summary
        assert "Jaimini Chara Karakas: Atmakaraka (Soul): Sun (27.70°)" in summary
        assert "Amatyakaraka (Career/Action): Saturn (25.40°)" in summary
        assert "Darakaraka (Spouse/Partnership): Mars (2.30°)" in summary
        assert "Vitality & Longevity Karakas: Sun (Prana/Vitality): House 9 in Virgo" in summary
        assert "Saturn (Ayushkaraka/Longevity): House 2 in Aquarius" in summary
        assert "Sarvashtakavarga (SAV Points by House from Lagna):" in summary
        assert "High Strength Houses (SAV >= 30 bindus):" in summary
        assert "Do NOT recite all 12 signs or scores in a raw list" in summary


class TestExtractCitations:
    """[n] marker parsing from model output."""

    def test_parses_markers(self):
        results = [_result(verse="1"), _result(verse="2", text="Moon.")]
        citations = extract_citations("According to [1] and also [2], the Sun rules.", results)
        assert len(citations) == 2
        assert citations[0].verse == "1"
        assert citations[0].work == "BPHS"
        assert citations[0].text == "The Sun in the first house."

    def test_ignores_out_of_range(self):
        results = [_result()]
        assert extract_citations("See [5] for details.", results) == []

    def test_dedupes_markers(self):
        results = [_result()]
        citations = extract_citations("[1] and again [1]", results)
        assert len(citations) == 1

    def test_no_markers(self):
        results = [_result()]
        assert extract_citations("No citations here.", results) == []


class TestFallbackSynthesizer:
    """Deterministic verbatim-reference synthesis."""

    def test_formats_results(self):
        results = [
            _result(verse="1"),
            _result(verse="2", text="The Moon in the second house."),
        ]
        answer = FallbackSynthesizer().synthesize("career?", results)
        assert "Regarding your question 'career?'" in answer.answer
        assert answer.model == "fallback"
        assert answer.question == "career?"
        assert len(answer.citations) == 2
        assert answer.citations[0].verse == "1"

    def test_empty_results(self):
        answer = FallbackSynthesizer().synthesize("Q", [])
        assert "No relevant references" in answer.answer
        assert answer.citations == []

    def test_birth_context_accepted(self):
        answer = FallbackSynthesizer().synthesize(
            "Q", [_result()], birth_context={"ascendant": "Aries"}
        )
        assert answer.answer  # context accepted, formatted verbatim

    def test_formats_natal_identity_results(self):
        results = [_result(verse="1")]
        answer = FallbackSynthesizer().synthesize("tell me about myself", results)
        assert "### 1. Cosmic Blueprint & Ascendant Archetype" in answer.answer
        assert "### 2. Emotional Landscape & Mind (Chandra & Nakshatra)" in answer.answer
        assert "### 3. Soul Purpose & Driving Vitality (Surya & Karakas)" in answer.answer
        assert "### 4. Key Strengths, Yogas & Karmic Evolution" in answer.answer

    def test_formats_remedial_results(self):
        results = [_result(verse="1")]
        answer = FallbackSynthesizer().synthesize("what remedies for Saturn?", results)
        assert "### 1. Core Afflictions & Karmic Imbalances" in answer.answer
        assert "### 2. Primary 43-Day Daytime Lal Kitab Upaya" in answer.answer
        assert "### 3. Creature & Household Seva" in answer.answer
        assert "### 4. Inviolable Savdhani (Strict Behavioral Precautions)" in answer.answer

    def test_formats_health_wellness_results(self):
        results = [_result(verse="1")]
        answer = FallbackSynthesizer().synthesize("tell me about health prediction in future", results)
        assert "### 1. Vitality Constitution & Physical Health Verdict" in answer.answer
        assert "### 2. Astrological Mechanism & Vulnerability Mapping" in answer.answer
        assert "### 3. Chronobiological & Health Sensitivity Windows" in answer.answer
        assert "### 4. Classical Ayurvedic & Lal Kitab Health Regimen" in answer.answer
        assert "sunrise and sunset" in answer.answer


class TestLLMSynthesizer:
    """LLM provider synthesis with a stubbed completion."""

    def test_synthesize_with_stub(self):
        class StubSynthesizer(LLMSynthesizer):
            def _complete(self, prompt: str) -> str:
                assert "Question:" in prompt
                return "The Sun gives career success [1]."

        synthesizer = StubSynthesizer(provider="openai", model="gpt-test")
        answer = synthesizer.synthesize("career?", [_result()])
        assert answer.answer == "The Sun gives career success [1]."
        assert answer.model == "gpt-test"
        assert len(answer.citations) == 1
        assert answer.citations[0].verse == "1"

    def test_unknown_provider_raises(self):
        synthesizer = LLMSynthesizer(provider="bogus")
        with pytest.raises(ValueError, match="Unknown LLM provider"):
            synthesizer._complete("prompt")

    def test_openai_missing_dependency_raises(self):
        if _module_available("openai"):
            pytest.skip("openai is installed")
        synthesizer = LLMSynthesizer(provider="openai")
        with pytest.raises(ImportError, match=r"nakshatra\[ai\]"):
            synthesizer._complete("prompt")

    def test_google_missing_dependency_raises(self):
        if _module_available("google.genai"):
            pytest.skip("google-genai is installed")
        synthesizer = LLMSynthesizer(provider="google")
        with pytest.raises(ImportError, match=r"nakshatra\[ai\]"):
            synthesizer._complete("prompt")

    def test_synthesize_empty_results_with_stub(self):
        class StubSynthesizer(LLMSynthesizer):
            def _complete(self, prompt: str) -> str:
                return "The corpus has no relevant references."

        synthesizer = StubSynthesizer()
        answer = synthesizer.synthesize("Q", [])
        assert answer.citations == []
        assert "References:" not in build_prompt("Q", [])

    def test_strip_trailing_references(self):
        from nakshatra.ai.synthesize import _clean_answer_text

        text = (
            "You have great career potential with 10th lord Moon [1].\n\n"
            "References:\n\n"
            "[1] Phaladeepika Ch. 10 Verse 1\n"
            "[2] Saravali Ch. 32 Verse 2\n"
        )
        cleaned = _clean_answer_text(text)
        assert "You have great career potential with 10th lord Moon [1]." in cleaned
        assert "References:" in cleaned

        text_ne = (
            "तपाईंको वैवाहिक जीवन उत्तम रहनेछ [१]।\n\n"
            "सन्दर्भहरू:\n"
            "[१] फलदीपिका च. १०\n"
        )
        cleaned_ne = _clean_answer_text(text_ne)
        assert "तपाईंको वैवाहिक जीवन उत्तम रहनेछ [१]।" in cleaned_ne
        assert "सन्दर्भहरू:" in cleaned_ne

    def test_google_live_when_key_present(self):
        if not os.environ.get("NAKSHATRA_LIVE"):
            pytest.skip("Live test (set NAKSHATRA_LIVE=1 to run)")
        google_key = os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY")
        if not google_key or not _module_available("google.genai"):
            pytest.skip("No Google API key or google-genai package")
        synthesizer = LLMSynthesizer(provider="google", model="gemini-3.8-flash")
        answer = synthesizer.synthesize("career?", [_result()])
        assert answer.model == "gemini-3.8-flash"
        assert len(answer.answer.strip()) > 0


class TestRouterFallbackAndDiscovery:
    def _clear_router_caches(self):
        from nakshatra.ai import synthesize as syn_mod

        with syn_mod._ROUTER_STATE_LOCK:
            syn_mod._MODEL_COOLDOWN_UNTIL.clear()
            syn_mod._DISCOVERED_MODELS_CACHE.clear()

    def test_timeout_falls_back_to_next_model_and_cools_down(self):
        self._clear_router_caches()
        calls: list[str] = []

        class _TimeoutErr(Exception):
            pass

        class _FakeCompletions:
            def create(self, **kwargs):
                m = kwargs["model"]
                calls.append(m)
                if m == "nakshatra-combo":
                    raise _TimeoutErr("Request timed out.")

                class _Msg:
                    content = "Sun in 10th indicates authority [1]."

                class _Choice:
                    message = _Msg()

                class _Resp:
                    choices = [_Choice()]

                return _Resp()

        class _FakeChat:
            completions = _FakeCompletions()

        class _FakeModels:
            def list(self, **_kw):
                class _M:
                    def __init__(self, mid):
                        self.id = mid

                class _Resp:
                    data = [_M("groq/llama-3.3-70b"), _M("text-embedding-3-small")]

                return _Resp()

        class _FakeClient:
            chat = _FakeChat()
            models = _FakeModels()

        synth = LLMSynthesizer(
            provider="openai",
            model="nakshatra-combo",
            api_key="k",
            base_url="http://127.0.0.1:20128/v1",
        )
        synth._client = _FakeClient()

        out1 = synth._complete_openai("career?")
        assert "authority" in out1
        assert calls == ["nakshatra-combo", "ag/gemini-3.8-flash"]

        # Second request skips cooled-down nakshatra-combo immediately.
        calls.clear()
        synth2 = LLMSynthesizer(
            provider="openai",
            model="nakshatra-combo",
            api_key="k",
            base_url="http://127.0.0.1:20128/v1",
        )
        synth2._client = _FakeClient()
        out2 = synth2._complete_openai("career?")
        assert "authority" in out2
        assert calls == ["ag/gemini-3.8-flash"]

    def test_connect_error_breaks_immediately_without_trying_fallbacks(self):
        self._clear_router_caches()
        calls: list[str] = []

        class ConnectError(Exception):
            pass

        class _FakeCompletions:
            def create(self, **kwargs):
                calls.append(kwargs["model"])
                raise ConnectError("Connection refused")

        class _FakeChat:
            completions = _FakeCompletions()

        class _FakeModels:
            def list(self, **_kw):
                return type("R", (), {"data": []})()

        class _FakeClient:
            chat = _FakeChat()
            models = _FakeModels()

        synth = LLMSynthesizer(
            provider="openai",
            model="nakshatra-combo",
            api_key="k",
            base_url="http://127.0.0.1:20128/v1",
        )
        synth._client = _FakeClient()

        with pytest.raises(ConnectError):
            synth._complete_openai("career?")
        assert calls == ["nakshatra-combo"]

    def test_discovered_models_exclude_non_chat_and_prioritize(self):
        self._clear_router_caches()

        class _M:
            def __init__(self, mid):
                self.id = mid

        class _FakeModels:
            def list(self, **_kw):
                return type(
                    "R",
                    (),
                    {
                        "data": [
                            _M("text-embedding-3-small"),
                            _M("openai/whisper-1"),
                            _M("groq/llama-3.3-70b"),
                            _M("gemini/gemini-2.5-pro"),
                        ]
                    },
                )()

        class _FakeClient:
            models = _FakeModels()

        synth = LLMSynthesizer(
            provider="openai",
            model="nakshatra-combo",
            api_key="k",
            base_url="http://127.0.0.1:20128/v1",
        )
        cands = synth._openai_candidates(_FakeClient())
        assert "text-embedding-3-small" not in cands
        assert "openai/whisper-1" not in cands
        assert "gemini/gemini-2.5-pro" in cands
        assert "groq/llama-3.3-70b" in cands
        assert cands.index("gemini/gemini-2.5-pro") < cands.index("groq/llama-3.3-70b")
