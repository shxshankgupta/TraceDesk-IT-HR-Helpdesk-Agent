"""Persistent ChromaDB vector store for policy document chunks."""

from __future__ import annotations

import contextlib
import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import chromadb
from chromadb.config import Settings as ChromaSettings

from helpdeskgraph.rag.chunking import TextChunk
from helpdeskgraph.rag.embeddings import Embedder

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class RetrievedChunk:
    """A single similarity-search hit returned from ChromaDB."""

    chunk_id: str
    doc_id: str
    title: str
    owner_team: str
    text: str
    score: float
    distance: float


def sanitize_collection_name(name: str) -> str:
    """Convert an arbitrary string into a valid ChromaDB collection name."""
    cleaned = re.sub(r"[^a-zA-Z0-9._-]+", "_", name).strip("_.-")
    return cleaned[:60] if cleaned else "helpdesk_docs"


def collection_name_for(model_name: str, chunk_size: int) -> str:
    """Deterministic collection name keyed by embedding model and chunk size."""
    short_model = model_name.split("/")[-1].lower().replace(".", "_")
    return sanitize_collection_name(f"hd_{short_model}_c{chunk_size}")


class ChromaPolicyStore:
    """Persistent ChromaDB collection wrapper for policy chunks."""

    def __init__(
        self,
        persist_dir: Path | str,
        collection_name: str,
        embedder: Embedder,
    ) -> None:
        self.persist_dir = Path(persist_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self.collection_name = sanitize_collection_name(collection_name)
        self.embedder = embedder
        self._client = chromadb.PersistentClient(
            path=str(self.persist_dir),
            settings=ChromaSettings(anonymized_telemetry=False, allow_reset=True),
        )
        self._collection = self._client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    def count(self) -> int:
        """Return total number of indexed chunks in the collection."""
        return int(self._collection.count())

    def reset_collection(self) -> None:
        """Drop and recreate the collection for clean re-indexing."""
        with contextlib.suppress(Exception):
            self._client.delete_collection(name=self.collection_name)
        self._collection = self._client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    def upsert_chunks(self, chunks: list[TextChunk]) -> int:
        """Embed and upsert ``chunks`` into ChromaDB in batches."""
        if not chunks:
            return 0
        texts = [c.text for c in chunks]
        embeddings = self.embedder.embed_documents(texts)
        ids = [c.chunk_id for c in chunks]
        metadatas: list[dict[str, Any]] = [
            {
                "doc_id": c.doc_id,
                "title": c.title,
                "owner_team": c.owner_team,
                "chunk_index": c.chunk_index,
                "start_char": c.start_char,
                "end_char": c.end_char,
            }
            for c in chunks
        ]
        batch_size = 100
        for i in range(0, len(chunks), batch_size):
            self._collection.upsert(
                ids=ids[i : i + batch_size],
                embeddings=embeddings[i : i + batch_size],  # type: ignore[arg-type]
                documents=texts[i : i + batch_size],
                metadatas=metadatas[i : i + batch_size],  # type: ignore[arg-type]
            )
        logger.info("Upserted %d chunks into %s", len(chunks), self.collection_name)
        return len(chunks)

    def search(self, query: str, top_k: int = 5) -> list[RetrievedChunk]:
        """Search the collection and return ranked ``RetrievedChunk`` hits."""
        if self.count() == 0:
            return []
        q_emb = self.embedder.embed_query(query)
        res = self._collection.query(
            query_embeddings=[q_emb],  # type: ignore[arg-type]
            n_results=min(top_k, self.count()),
            include=["documents", "metadatas", "distances"],
        )
        ids_list = (res.get("ids") or [[]])[0]
        docs_list = (res.get("documents") or [[]])[0]
        metas_list = (res.get("metadatas") or [[]])[0]
        dists_list = (res.get("distances") or [[]])[0]

        hits: list[RetrievedChunk] = []
        for cid, doc_text, meta, dist in zip(ids_list, docs_list, metas_list, dists_list, strict=True):
            meta_dict = meta or {}
            dist_val = float(dist)
            score_val = max(0.0, 1.0 - dist_val)
            hits.append(
                RetrievedChunk(
                    chunk_id=str(cid),
                    doc_id=str(meta_dict.get("doc_id", "")),
                    title=str(meta_dict.get("title", "")),
                    owner_team=str(meta_dict.get("owner_team", "")),
                    text=str(doc_text or ""),
                    score=round(score_val, 4),
                    distance=round(dist_val, 4),
                )
            )
        return hits
