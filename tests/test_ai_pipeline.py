"""Tests for the deep ConsultationPipeline seam."""

from __future__ import annotations

from nakshatra.ai.corpus import CorpusChunk
from nakshatra.ai.retrieval import SearchResult
from nakshatra.ai.synthesize import Answer, BaseSynthesizer


class _FakeRetriever:
    def search(self, query: str, top_k: int = 5, birth_context=None):
        return [
            SearchResult(
                chunk=CorpusChunk(
                    work="BPHS",
                    chapter="1",
                    verse="1",
                    chunk_id="BPHS-1-1-0",
                    text="Sun in Aries gives vitality.",
                    topics=["Sun"],
                    source_file="bphs.txt",
                    char_start=0,
                    char_end=28,
                    tier="verse",
                ),
                score=0.95,
            )
        ]


class _MinimalSynthesizer(BaseSynthesizer):
    def synthesize(self, question, results, birth_context=None, language="en", chat_history=None):
        history_len = len(chat_history or [])
        return Answer(
            question=question,
            answer=f"Grounded reply ({language}, history={history_len})",
            citations=[],
            model="fake-jyotish",
        )


def test_consultation_pipeline_run_and_stream():
    from nakshatra.ai.pipeline import ConsultationPipeline

    pipeline = ConsultationPipeline()
    answer, results = pipeline.run(
        "What does my Sun mean?",
        retriever=_FakeRetriever(),
        synthesizer=_MinimalSynthesizer(),
        language="en",
        chat_history=[{"role": "user", "content": "Hello"}],
    )
    assert answer.model == "fake-jyotish"
    assert "history=1" in answer.answer
    assert len(results) == 1

    stream, s_results = pipeline.stream(
        "Follow up",
        retriever=_FakeRetriever(),
        synthesizer=_MinimalSynthesizer(),
        language="ne",
    )
    text = "".join(stream)
    assert "ne, history=0" in text
    assert len(s_results) == 1
