"""Policy document loader and ChromaDB ingestion pipeline."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from pathlib import Path

from helpdeskgraph.config import PROJECT_ROOT
from helpdeskgraph.rag.chunking import chunk_document
from helpdeskgraph.rag.embeddings import Embedder, get_embedder
from helpdeskgraph.rag.store import ChromaPolicyStore, collection_name_for

logger = logging.getLogger(__name__)

DOCS_DIR = PROJECT_ROOT / "data" / "docs"
_FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n(.*)$", re.DOTALL)


@dataclass(frozen=True)
class PolicyDocument:
    """Parsed markdown policy document with frontmatter metadata."""

    doc_id: str
    title: str
    owner_team: str
    effective_date: str
    version: str
    body: str
    path: Path


def _parse_frontmatter(raw: str) -> tuple[dict[str, str], str]:
    match = _FRONTMATTER_RE.match(raw)
    if not match:
        raise ValueError("Policy document missing YAML frontmatter block")
    header, body = match.group(1), match.group(2).strip()
    meta: dict[str, str] = {}
    for line in header.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        meta[key.strip()] = value.strip().strip('"').strip("'")
    return meta, body


def load_policy_documents(docs_dir: Path | str = DOCS_DIR) -> list[PolicyDocument]:
    """Load and validate all markdown policy documents from ``docs_dir``."""
    directory = Path(docs_dir)
    if not directory.is_dir():
        raise FileNotFoundError(f"Policy docs directory not found: {directory}")

    docs: list[PolicyDocument] = []
    seen_ids: set[str] = set()
    for path in sorted(directory.glob("*.md")):
        raw = path.read_text(encoding="utf-8")
        meta, body = _parse_frontmatter(raw)
        doc_id = meta.get("id", "").strip()
        title = meta.get("title", "").strip()
        owner_team = meta.get("owner_team", "").strip()
        if not doc_id or not title or not owner_team:
            raise ValueError(f"Document {path.name} missing required id/title/owner_team metadata")
        if doc_id in seen_ids:
            raise ValueError(f"Duplicate policy document ID detected: {doc_id}")
        seen_ids.add(doc_id)
        docs.append(
            PolicyDocument(
                doc_id=doc_id,
                title=title,
                owner_team=owner_team,
                effective_date=meta.get("effective_date", ""),
                version=meta.get("version", "1.0"),
                body=body,
                path=path,
            )
        )
    return docs


def get_policy_document_by_id(
    doc_id: str,
    docs_dir: Path | str = DOCS_DIR,
) -> PolicyDocument | None:
    """Return a single policy document by exact ID (case-insensitive)."""
    target = doc_id.strip().upper()
    for doc in load_policy_documents(docs_dir):
        if doc.doc_id.upper() == target:
            return doc
    return None


def ingest_policies(
    *,
    docs_dir: Path | str = DOCS_DIR,
    persist_dir: Path | str | None = None,
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2",
    chunk_size: int = 500,
    overlap_ratio: float = 0.10,
    reset: bool = True,
    embedder: Embedder | None = None,
) -> ChromaPolicyStore:
    """Load, chunk, embed, and store all policy docs in ChromaDB."""
    target_dir = Path(persist_dir) if persist_dir is not None else PROJECT_ROOT / "data" / "chroma_db"
    active_embedder = embedder if embedder is not None else get_embedder(embedding_model)
    col_name = collection_name_for(embedding_model, chunk_size)
    store = ChromaPolicyStore(
        persist_dir=target_dir,
        collection_name=col_name,
        embedder=active_embedder,
    )
    if reset:
        store.reset_collection()

    docs = load_policy_documents(docs_dir)
    all_chunks = []
    for doc in docs:
        chunks = chunk_document(
            doc_id=doc.doc_id,
            title=doc.title,
            owner_team=doc.owner_team,
            body=f"{doc.title} ({doc.doc_id}, Owner: {doc.owner_team})\n\n{doc.body}",
            chunk_size=chunk_size,
            overlap_ratio=overlap_ratio,
        )
        all_chunks.extend(chunks)

    store.upsert_chunks(all_chunks)
    return store
