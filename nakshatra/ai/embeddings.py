"""
Nakshatra Embeddings - NumPy vector store for corpus chunks.

- BaseEmbedder: embedder interface (dim + embed/embed_query)
- SentenceTransformerEmbedder: adapter over sentence-transformers
  (optional [ai] extra, lazily imported)
- HashingEmbedder: deterministic hash-bag embedder for tests and
  zero-dependency environments
- EmbeddingStore: L2-normalized NumPy dot-product (cosine) store with
  save/load persistence
"""

from __future__ import annotations

import hashlib
import json
import os
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

import numpy as np
from pydantic import BaseModel, Field

from nakshatra.ai.corpus import CorpusChunk


class BaseEmbedder(ABC):
    """Interface for text embedders."""

    @property
    @abstractmethod
    def dim(self) -> int:
        """Dimensionality of embedding vectors."""

    @abstractmethod
    def embed(self, texts: list[str]) -> np.ndarray:
        """Embed a batch of texts into a (n, dim) array."""

    def embed_passages(self, texts: list[str]) -> np.ndarray:
        """Embed a batch of corpus passages (allows model-specific prefixes)."""
        return self.embed(texts)

    def embed_query(self, text: str) -> np.ndarray:
        """Embed a single query string."""
        vector: np.ndarray = self.embed([text])[0]
        return vector


DEFAULT_EMBEDDING_MODEL = "intfloat/multilingual-e5-base"


def get_default_embedding_model() -> str:
    """Return configured embedding model name (env EMBEDDING_MODEL or multilingual E5 base)."""
    return os.environ.get("EMBEDDING_MODEL") or DEFAULT_EMBEDDING_MODEL


class SentenceTransformerEmbedder(BaseEmbedder):
    """Semantic embedder backed by sentence-transformers.

    Requires the optional [ai] extra: pip install 'nakshatra[ai]'
    """

    def __init__(self, model_name: str | None = None) -> None:
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as e:
            raise ImportError(
                "sentence-transformers is required for semantic embeddings. "
                "Install it with: pip install 'nakshatra[ai]'"
            ) from e
        self.model_name = model_name or get_default_embedding_model()
        self._model = SentenceTransformer(self.model_name)

    @property
    def dim(self) -> int:
        return int(self._model.get_sentence_embedding_dimension() or 0)

    def _uses_e5_prefixes(self) -> bool:
        return "e5" in self.model_name.lower()

    def embed(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        vectors = self._model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        return np.asarray(vectors, dtype=np.float32)

    def embed_passages(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        if self._uses_e5_prefixes():
            texts = [t if t.startswith("passage: ") else f"passage: {t}" for t in texts]
        return self.embed(texts)

    def embed_query(self, text: str) -> np.ndarray:
        if self._uses_e5_prefixes() and not text.startswith("query: "):
            text = f"query: {text}"
        vector: np.ndarray = self.embed([text])[0]
        return vector


class HashingEmbedder(BaseEmbedder):
    """Deterministic hash-bag embedder (tests / zero-dependency fallback).

    Tokens are hashed into a fixed-size bag-of-words vector. Not
    semantically meaningful, but deterministic and dependency-free.
    """

    def __init__(self, dim: int = 256) -> None:
        self._dim = dim

    @property
    def dim(self) -> int:
        return self._dim

    def embed(self, texts: list[str]) -> np.ndarray:
        vectors = np.zeros((len(texts), self._dim), dtype=np.float32)
        for row, text in enumerate(texts):
            for token in text.lower().split():
                digest = hashlib.md5(token.encode("utf-8")).hexdigest()
                index = int(digest, 16) % self._dim
                vectors[row, index] += 1.0
        return vectors


class SearchResult(BaseModel):
    """A retrieved chunk with its similarity score."""

    chunk: CorpusChunk
    score: float = Field(..., description="Cosine similarity in [-1, 1]")


class EmbeddingStore:
    """NumPy dot-product vector store with cosine-similarity search.

    Vectors are L2-normalized on insert, so dot product equals cosine
    similarity. Records are full CorpusChunk dumps, making the store
    self-contained at query time.
    """

    def __init__(self) -> None:
        self._vectors: np.ndarray = np.empty((0, 0), dtype=np.float32)
        self._records: list[dict[str, Any]] = []
        self._dim: int = 0

    def __len__(self) -> int:
        return len(self._records)

    @property
    def dim(self) -> int:
        return self._dim

    @property
    def chunks(self) -> list[CorpusChunk]:
        """All chunks in the store, in insertion order."""
        return [CorpusChunk(**record) for record in self._records]

    def add(self, chunks: list[CorpusChunk], vectors: np.ndarray) -> None:
        """Add chunks with their embedding vectors."""
        if not chunks:
            return
        vectors = np.atleast_2d(np.asarray(vectors, dtype=np.float32))
        if vectors.shape[0] != len(chunks):
            raise ValueError(
                f"Chunk/vector count mismatch: {len(chunks)} chunks, {vectors.shape[0]} vectors"
            )
        if self._dim and vectors.shape[1] != self._dim:
            raise ValueError(f"Dimension mismatch: store has {self._dim}, got {vectors.shape[1]}")
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        norms = np.where(norms == 0.0, 1.0, norms)
        vectors = vectors / norms
        if self._records:
            self._vectors = np.vstack([self._vectors, vectors])
        else:
            self._vectors = vectors
        self._records.extend(chunk.model_dump() for chunk in chunks)
        self._dim = int(vectors.shape[1])

    def add_records(self, chunks: list[CorpusChunk]) -> None:
        """Record chunks without embedding vectors (BM25-only mode)."""
        self._records.extend(chunk.model_dump() for chunk in chunks)

    def build(
        self,
        chunks: list[CorpusChunk],
        embedder: BaseEmbedder,
        batch_size: int = 32,
    ) -> None:
        """Embed chunk texts and add them to the store."""
        texts = [chunk.text for chunk in chunks]
        for start in range(0, len(texts), batch_size):
            batch = texts[start : start + batch_size]
            vectors = embedder.embed_passages(batch)
            self.add(chunks[start : start + batch_size], vectors)

    def search(self, query: np.ndarray, top_k: int = 5) -> list[SearchResult]:
        """Return the top_k most similar chunks by cosine similarity."""
        return [result for _index, result in self.search_with_indices(query, top_k)]

    def search_with_indices(
        self, query: np.ndarray, top_k: int = 5
    ) -> list[tuple[int, SearchResult]]:
        """Return top_k (chunk_index, result) pairs by cosine similarity.

        The index is the chunk's position in the store (insertion order,
        matching :attr:`chunks`). Callers must use it — never match a hit
        back to a chunk by its serialized content: two identical chunks
        serialize identically and would collapse to one index.
        """
        if not self._records or self._vectors.size == 0:
            return []
        query_vec = np.asarray(query, dtype=np.float32).ravel()
        if self._dim and query_vec.shape[0] != self._dim:
            raise ValueError(
                f"Query embedding dimension mismatch: store has dim={self._dim}, got dim={query_vec.shape[0]}"
            )
        norm = float(np.linalg.norm(query_vec))
        if norm == 0.0:
            return []
        normalized_vec = query_vec / norm
        scores = self._vectors @ normalized_vec
        top_indices = np.argsort(-scores)[:top_k]
        return [
            (
                int(index),
                SearchResult(
                    chunk=CorpusChunk(**self._records[int(index)]),
                    score=float(scores[int(index)]),
                ),
            )
            for index in top_indices
        ]

    def save(self, index_dir: str | Path) -> None:
        """Persist the store to index_dir (vectors.npy + records.json)."""
        index_path = Path(index_dir)
        index_path.mkdir(parents=True, exist_ok=True)
        np.save(index_path / "vectors.npy", self._vectors)
        (index_path / "records.json").write_text(json.dumps(self._records), encoding="utf-8")

    @classmethod
    def load(cls, index_dir: str | Path) -> EmbeddingStore:
        """Load a store persisted by save()."""
        index_path = Path(index_dir)
        vectors = np.load(index_path / "vectors.npy")
        records = json.loads((index_path / "records.json").read_text(encoding="utf-8"))
        store = cls()
        store._vectors = np.atleast_2d(np.asarray(vectors, dtype=np.float32))
        store._records = records
        store._dim = int(vectors.shape[1]) if vectors.size else 0
        return store
