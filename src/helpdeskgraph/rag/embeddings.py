"""Embedding provider abstraction supporting sentence-transformers models."""

from __future__ import annotations

import logging
from functools import lru_cache
from typing import Protocol

logger = logging.getLogger(__name__)

SUPPORTED_EMBEDDING_MODELS: tuple[str, ...] = (
    "sentence-transformers/all-MiniLM-L6-v2",
    "BAAI/bge-small-en-v1.5",
)


class Embedder(Protocol):
    """Protocol for dense text embedders."""

    model_name: str

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Encode document chunks into normalized dense vectors."""
        ...

    def embed_query(self, query: str) -> list[float]:
        """Encode a single query string into a normalized dense vector."""
        ...


class SentenceTransformerEmbedder:
    """Wrapper around ``sentence_transformers.SentenceTransformer``.

    Applies the recommended BGE query instruction prefix automatically when
    using ``BAAI/bge-*`` models for improved retrieval accuracy.
    """

    def __init__(self, model_name: str = "sentence-transformers/all-MiniLM-L6-v2") -> None:
        from sentence_transformers import SentenceTransformer

        self.model_name = model_name
        self._is_bge = "bge-" in model_name.lower()
        logger.info("Loading embedding model: %s", model_name)
        self._model = SentenceTransformer(model_name, device="cpu")

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        vecs = self._model.encode(
            texts,
            batch_size=32,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return [list(map(float, row)) for row in vecs]

    def embed_query(self, query: str) -> list[float]:
        prompt_text = (
            f"Represent this sentence for searching relevant passages: {query}"
            if self._is_bge
            else query
        )
        vec = self._model.encode(
            [prompt_text],
            normalize_embeddings=True,
            show_progress_bar=False,
        )[0]
        return [float(x) for x in vec]


@lru_cache(maxsize=4)
def get_embedder(model_name: str) -> SentenceTransformerEmbedder:
    """Return a cached CPU SentenceTransformer embedder for ``model_name``."""
    return SentenceTransformerEmbedder(model_name=model_name)
