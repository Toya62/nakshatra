"""Deep ConsultationPipeline seam orchestrating retrieval -> synthesis -> streaming."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any, Protocol

from nakshatra.ai.openui import UiMode
from nakshatra.ai.prompts import SupportedLanguage
from nakshatra.ai.retrieval import SearchResult
from nakshatra.ai.synthesize import Answer, BaseSynthesizer


class RetrieverProtocol(Protocol):
    """Minimal retriever seam required by ConsultationPipeline."""

    def search(
        self,
        query: str,
        top_k: int = 5,
        *,
        birth_context: dict[str, Any] | None = None,
    ) -> list[SearchResult]: ...


class ConsultationPipeline:
    """Single deep module coordinating RAG retrieval and chart-grounded synthesis."""

    def _build_kwargs(
        self,
        *,
        birth_context: dict[str, Any] | None,
        language: SupportedLanguage,
        ui_mode: UiMode,
        chat_history: list[dict] | None,
    ) -> dict[str, Any]:
        kwargs: dict[str, Any] = {
            "birth_context": birth_context,
            "language": language,
        }
        if ui_mode != "markdown":
            kwargs["ui_mode"] = ui_mode
        if chat_history:
            kwargs["chat_history"] = chat_history
        return kwargs

    def run(
        self,
        question: str,
        *,
        retriever: RetrieverProtocol,
        synthesizer: BaseSynthesizer,
        top_k: int = 5,
        birth_context: dict[str, Any] | None = None,
        language: SupportedLanguage = "en",
        ui_mode: UiMode = "markdown",
        chat_history: list[dict] | None = None,
    ) -> tuple[Answer, list[SearchResult]]:
        """Retrieve scriptural passages and synthesize a grounded consultation."""
        results = retriever.search(question, top_k=top_k, birth_context=birth_context)
        kwargs = self._build_kwargs(
            birth_context=birth_context,
            language=language,
            ui_mode=ui_mode,
            chat_history=chat_history,
        )
        answer = synthesizer.synthesize(question, results, **kwargs)
        return answer, results

    def stream(
        self,
        question: str,
        *,
        retriever: RetrieverProtocol,
        synthesizer: BaseSynthesizer,
        top_k: int = 5,
        birth_context: dict[str, Any] | None = None,
        language: SupportedLanguage = "en",
        ui_mode: UiMode = "markdown",
        chat_history: list[dict] | None = None,
    ) -> tuple[Iterator[str], list[SearchResult]]:
        """Retrieve scriptural passages and stream consultation tokens."""
        results = retriever.search(question, top_k=top_k, birth_context=birth_context)
        kwargs = self._build_kwargs(
            birth_context=birth_context,
            language=language,
            ui_mode=ui_mode,
            chat_history=chat_history,
        )
        token_stream = synthesizer.synthesize_stream(question, results, **kwargs)
        return token_stream, results


default_pipeline = ConsultationPipeline()
