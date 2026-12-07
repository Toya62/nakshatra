"""
Nakshatra RAG Service - stateful retrieval + synthesis pipeline.

RAGService ties together corpus ingestion, the embedding store,
hybrid BM25/dense retrieval, and cited answer synthesis. The
FastAPI app keeps one module-level instance; embedder and
synthesizer can be injected for tests or alternative backends.
"""

from __future__ import annotations

import importlib.util
import logging
import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any, Literal

from nakshatra.ai.corpus import CorpusChunk, IngestResult, ingest_corpus
from nakshatra.ai.embeddings import (
    BaseEmbedder,
    EmbeddingStore,
    SentenceTransformerEmbedder,
)
from nakshatra.ai.openui import UiMode
from nakshatra.ai.pipeline import default_pipeline
from nakshatra.ai.retrieval import HybridRetriever, SearchResult
from nakshatra.ai.synthesize import (
    Answer,
    BaseSynthesizer,
    FallbackSynthesizer,
    LLMSynthesizer,
    OllamaSynthesizer,
    SupportedLanguage,
)

logger = logging.getLogger(__name__)

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

DEFAULT_CORPUS_DIR = "corpus"
DEFAULT_INDEX_DIR = "index"


def validate_birth_context(birth_context: dict[str, Any] | None) -> list[str]:
    """Validate a client-supplied raw ``birth_context`` dict.

    Task 13 step 8: a client dict must never be trusted verbatim as ground
    truth. Returns a list of problems (empty = valid). A chart built by
    the server (``ChartData.model_dump()``) always passes: non-empty
    ``planets`` (each with a name and house), non-empty ``houses`` (each
    with a house number), and ``dashas`` carrying the Vimshottari ranges.
    Missing/empty/misshapen fields are problems; the API rejects the
    request with them (400) instead of letting the model reason over a
    hollow chart. Internal callers that pass partial dicts (e.g. the
    retrieval concept expansion, which only reads ``ascendant`` /
    ``moon_sign``) do not go through this check — it guards the API
    trust boundary only.
    """
    problems: list[str] = []
    if birth_context is None:
        return problems
    if not isinstance(birth_context, dict):
        return ["birth_context must be an object"]
    planets = birth_context.get("planets")
    if not isinstance(planets, list) or not planets:
        problems.append("birth_context.planets is missing or empty")
    else:
        for planet in planets:
            if not isinstance(planet, dict) or not planet.get("name"):
                problems.append("birth_context.planets entries must have a 'name'")
                break
            if "house" not in planet:
                problems.append("birth_context.planets entries must have a 'house'")
                break
    houses = birth_context.get("houses")
    if not isinstance(houses, list) or not houses:
        problems.append("birth_context.houses is missing or empty")
    else:
        for house in houses:
            if not isinstance(house, dict) or "house" not in house:
                problems.append("birth_context.houses entries must have a 'house' number")
                break
    dashas = birth_context.get("dashas")
    if not isinstance(dashas, dict) or not dashas:
        problems.append("birth_context.dashas is missing or empty")
    elif "mahadashas" not in dashas and "current_md" not in dashas:
        problems.append("birth_context.dashas must carry 'mahadashas' or 'current_md'")
    return problems


def _module_available(name: str) -> bool:
    """Check importability without triggering parent-package errors."""
    try:
        return importlib.util.find_spec(name) is not None
    except ImportError:
        return False


def _default_embedder() -> BaseEmbedder | None:
    """Semantic embedder when sentence-transformers is installed."""
    if _module_available("sentence_transformers"):
        return SentenceTransformerEmbedder()
    return None


DEFAULT_HF_MODEL = "Qwen/Qwen2.5-72B-Instruct"
DEFAULT_HF_BASE_URL = "https://router.huggingface.co/v1"


class ChainedSynthesizer(BaseSynthesizer):
    """Try configured LLM synthesizers in priority order before falling back."""

    def __init__(self, providers: list[BaseSynthesizer]) -> None:
        self.providers = providers
        self.model = getattr(providers[0], "model", "chained") if providers else "fallback"
        self.provider = getattr(providers[0], "provider", "chained") if providers else "fallback"

    def synthesize(
        self,
        question: str,
        results: list[SearchResult],
        birth_context: dict[str, Any] | None = None,
        language: SupportedLanguage = "en",
        ui_mode: UiMode = "markdown",
        chat_history: list[dict] | None = None,
    ) -> Answer:
        for synth in self.providers:
            ans = synth.synthesize(
                question,
                results,
                birth_context=birth_context,
                language=language,
                ui_mode=ui_mode,
                chat_history=chat_history,
            )
            if ans.model != "fallback":
                self.model = ans.model
                self.provider = getattr(synth, "provider", self.provider)
                return ans
        return FallbackSynthesizer().synthesize(
            question,
            results,
            birth_context=birth_context,
            language=language,
            ui_mode=ui_mode,
            chat_history=chat_history,
        )

    def synthesize_stream(
        self,
        question: str,
        results: list[SearchResult],
        birth_context: dict[str, Any] | None = None,
        language: SupportedLanguage = "en",
        ui_mode: UiMode = "markdown",
        chat_history: list[dict] | None = None,
    ) -> Iterator[str]:
        for synth in self.providers:
            buffered: list[str] = []
            try:
                for token in synth.synthesize_stream(
                    question,
                    results,
                    birth_context=birth_context,
                    language=language,
                    ui_mode=ui_mode,
                    chat_history=chat_history,
                ):
                    if not buffered and "service temporarily unavailable" in token:
                        # Primary degraded to FallbackSynthesizer notice; try next configured provider first.
                        buffered = []
                        raise RuntimeError("Primary degraded to fallback")
                    buffered.append(token)
                    yield token
                if buffered:
                    self.model = getattr(synth, "model", self.model)
                    self.provider = getattr(synth, "provider", self.provider)
                    return
            except Exception:
                if buffered:
                    return
                continue
        fb = FallbackSynthesizer()
        self.model = "fallback"
        self.provider = "fallback"
        yield from fb.synthesize_stream(
            question,
            results,
            birth_context=birth_context,
            language=language,
            ui_mode=ui_mode,
            chat_history=chat_history,
        )


def _default_synthesizer() -> BaseSynthesizer:
    """LLM synthesizer priority: 9router/router -> HuggingFace -> Google GenAI -> OpenAI -> Ollama -> Fallback."""
    ai_provider = (os.environ.get("AI_PROVIDER") or "").lower().strip()
    google_key = os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY")
    openai_base_url = os.environ.get("OPENAI_BASE_URL")
    openai_api_key = os.environ.get("OPENAI_API_KEY")
    hf_api_key = os.environ.get("HF_API_KEY")

    providers: list[BaseSynthesizer] = []

    if (
        ai_provider in ("9router", "router")
        or (openai_base_url and ai_provider not in ("google", "openai", "huggingface", "hf"))
    ) and _module_available("openai"):
        providers.append(
            LLMSynthesizer(
                provider="openai",
                model=os.environ.get("OPENAI_MODEL", "nakshatra-combo"),
                api_key=openai_api_key,
                base_url=openai_base_url,
            )
        )

    # M1 (fix list): HF engages only when explicitly selected. Key presence
    # alone must not switch production off Google/Gemini.
    if ai_provider in ("huggingface", "hf") and hf_api_key and _module_available("openai"):
        providers.append(
            LLMSynthesizer(
                provider="openai",
                model=os.environ.get("HF_MODEL", DEFAULT_HF_MODEL),
                api_key=hf_api_key,
                base_url=os.environ.get("HF_BASE_URL", DEFAULT_HF_BASE_URL),
            )
        )

    is_session_token = bool(google_key and google_key.startswith("AQ."))
    if google_key and not is_session_token and _module_available("google.genai"):
        providers.append(
            LLMSynthesizer(provider="google", model="gemini-3.8-flash", api_key=google_key)
        )

    if (ai_provider == "openai" or openai_api_key) and not openai_base_url and _module_available("openai"):
        providers.append(
            LLMSynthesizer(
                provider="openai",
                model=os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
                api_key=openai_api_key,
            )
        )

    if (
        os.environ.get("USE_OLLAMA")
        or os.environ.get("OLLAMA_HOST")
        or os.environ.get("OLLAMA_MODEL")
    ) and _module_available("openai"):
        providers.append(
            OllamaSynthesizer(
                model=os.environ.get("OLLAMA_MODEL", "qwen2.5:3b"),
                base_url=os.environ.get("OLLAMA_HOST", "http://localhost:11434/v1"),
            )
        )

    if not providers:
        return FallbackSynthesizer()
    if len(providers) == 1:
        return providers[0]
    return ChainedSynthesizer(providers)


def _read_corpus_chunks(index_dir: str | Path) -> list[CorpusChunk]:
    """Read chunks from a persisted corpus.jsonl index."""
    path = Path(index_dir) / "corpus.jsonl"
    if not path.is_file():
        return []
    chunks: list[CorpusChunk] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            chunks.append(CorpusChunk.model_validate_json(line))
    return chunks


class RAGService:
    """Stateful RAG pipeline: ingest, load, ask.

    Parameters
    ----------
    embedder:
        Embedder for dense retrieval. ``None`` (default)
        auto-detects sentence-transformers; ``False`` forces
        BM25-only mode; an instance is used as given.
    synthesizer:
        Answer synthesizer. ``None`` (default) auto-detects
        an LLM provider from API keys, falling back to
        verbatim reference synthesis.
    """

    def __init__(
        self,
        embedder: BaseEmbedder | None | Literal[False] = None,
        synthesizer: BaseSynthesizer | None = None,
    ) -> None:
        self._embedder = embedder
        self._synthesizer = synthesizer
        self._retrievers: dict[str, HybridRetriever] = {}

    def _get_embedder(self) -> BaseEmbedder | None:
        if self._embedder is None:
            self._embedder = _default_embedder()
        if self._embedder is False:
            return None
        return self._embedder

    def _get_synthesizer(self) -> BaseSynthesizer:
        if self._synthesizer is None:
            self._synthesizer = _default_synthesizer()
        return self._synthesizer

    @property
    def embedder(self) -> BaseEmbedder | None:
        """The active embedder (None in BM25-only mode)."""
        return self._get_embedder()

    @property
    def synthesizer(self) -> BaseSynthesizer:
        """The active synthesizer (LLM chain, or deterministic fallback)."""
        return self._get_synthesizer()

    def ingest(
        self,
        corpus_dir: str | Path = DEFAULT_CORPUS_DIR,
        index_dir: str | Path = DEFAULT_INDEX_DIR,
    ) -> IngestResult:
        """Ingest a corpus directory and (re)build the index.

        Writes corpus.jsonl + manifest.json via ingest_corpus,
        then persists an EmbeddingStore (with vectors when an
        embedder is available, records-only otherwise).
        """
        result = ingest_corpus(corpus_dir, index_dir)
        chunks = _read_corpus_chunks(index_dir)
        if chunks:
            store = EmbeddingStore()
            embedder = self._get_embedder()
            if embedder is not None:
                store.build(chunks, embedder)
            else:
                store.add_records(chunks)
            store.save(index_dir)
        self._retrievers.pop(str(Path(index_dir).resolve()), None)
        return result

    def load(self, index_dir: str | Path = DEFAULT_INDEX_DIR) -> HybridRetriever:
        """Load (and cache) a retrieval index from disk."""
        key = str(Path(index_dir).resolve())
        if key not in self._retrievers:
            index_path = Path(index_dir)
            if (index_path / "vectors.npy").is_file():
                store = EmbeddingStore.load(index_dir)
            else:
                # CLI-ingested corpus without vectors: BM25-only
                chunks = _read_corpus_chunks(index_dir)
                if not chunks:
                    raise FileNotFoundError(
                        f"No index found at {index_dir}. Run POST /rag/ingest first."
                    )
                store = EmbeddingStore()
                store.add_records(chunks)
            embedder = self._get_embedder()
            if embedder is not None and store._vectors.size > 0 and store.dim != embedder.dim:
                raise ValueError(
                    f"Embedding dimension mismatch for index '{index_dir}': "
                    f"stored dim={store.dim}, embedder dim={embedder.dim}. Rebuild index."
                )
            if embedder is None or store._vectors.size == 0:
                logger.warning(
                    "Retrieval for index '%s' running in bm25-only mode (embedder=%s, vectors=%s).",
                    index_dir,
                    "present" if embedder is not None else "missing",
                    store._vectors.shape,
                )
            self._retrievers[key] = HybridRetriever(store, embedder=embedder)
        return self._retrievers[key]

    def retrieval_mode(self, index_dir: str | Path = DEFAULT_INDEX_DIR) -> str:
        """Return active retrieval mode ('hybrid', 'bm25-only', or 'not-loaded').

        'not-loaded' means load() has never run for this index, so no mode
        claim can be made yet; callers must not read it as degraded mode.
        """
        key = str(Path(index_dir).resolve())
        retriever = self._retrievers.get(key)
        if retriever is None:
            return "not-loaded"
        vectors = getattr(retriever._store, "_vectors", None)
        has_vectors = vectors is not None and vectors.size > 0
        if retriever._embedder is not None and has_vectors:
            return "hybrid"
        return "bm25-only"

    def ask(
        self,
        question: str,
        index_dir: str | Path = DEFAULT_INDEX_DIR,
        top_k: int = 5,
        birth_context: dict | None = None,
        language: SupportedLanguage = "en",
        ui_mode: UiMode = "markdown",
        chat_history: list[dict] | None = None,
    ) -> tuple[Answer, list[SearchResult]]:
        """Retrieve references and synthesize a cited answer."""
        retriever = self.load(index_dir)
        synthesizer = self._get_synthesizer()
        return default_pipeline.run(
            question,
            retriever=retriever,
            synthesizer=synthesizer,
            top_k=top_k,
            birth_context=birth_context,
            language=language,
            ui_mode=ui_mode,
            chat_history=chat_history,
        )

    def ask_stream(
        self,
        question: str,
        index_dir: str | Path = DEFAULT_INDEX_DIR,
        top_k: int = 5,
        birth_context: dict | None = None,
        language: SupportedLanguage = "en",
        ui_mode: UiMode = "markdown",
        chat_history: list[dict] | None = None,
    ) -> tuple[Iterator[str], list[SearchResult], BaseSynthesizer]:
        """Retrieve references and stream synthesized answer tokens."""
        retriever = self.load(index_dir)
        synthesizer = self._get_synthesizer()
        stream, results = default_pipeline.stream(
            question,
            retriever=retriever,
            synthesizer=synthesizer,
            top_k=top_k,
            birth_context=birth_context,
            language=language,
            ui_mode=ui_mode,
            chat_history=chat_history,
        )
        return stream, results, synthesizer
