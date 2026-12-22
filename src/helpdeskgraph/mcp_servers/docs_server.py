"""FastMCP Policy Docs tool server exposing ``search_docs`` and ``get_doc``."""

from __future__ import annotations

import hmac
from pathlib import Path
from typing import Any

from helpdeskgraph.clients.errors import AuthError, HelpdeskClientError, NotFoundError, ToolError
from helpdeskgraph.config import Settings, get_settings
from helpdeskgraph.rag.embeddings import get_embedder
from helpdeskgraph.rag.ingest import DOCS_DIR, get_policy_document_by_id, ingest_policies
from helpdeskgraph.rag.store import ChromaPolicyStore, collection_name_for


class DocsService:
    """Service layer backing both MCP docs tools and direct unit tests."""

    def __init__(
        self,
        *,
        store: ChromaPolicyStore | None = None,
        settings: Settings | None = None,
        docs_dir: Path | str = DOCS_DIR,
    ) -> None:
        self._cfg = settings or get_settings()
        self._docs_dir = Path(docs_dir)
        self._store = store

    def _get_store(self) -> ChromaPolicyStore:
        if self._store is not None:
            return self._store
        embedder = get_embedder(self._cfg.EMBEDDING_MODEL)
        col_name = collection_name_for(self._cfg.EMBEDDING_MODEL, self._cfg.RAG_CHUNK_SIZE)
        store = ChromaPolicyStore(
            persist_dir=self._cfg.CHROMA_PATH,
            collection_name=col_name,
            embedder=embedder,
        )
        if store.count() == 0:
            store = ingest_policies(
                docs_dir=self._docs_dir,
                persist_dir=self._cfg.CHROMA_PATH,
                embedding_model=self._cfg.EMBEDDING_MODEL,
                chunk_size=self._cfg.RAG_CHUNK_SIZE,
                overlap_ratio=self._cfg.RAG_CHUNK_OVERLAP_RATIO,
                reset=False,
                embedder=embedder,
            )
        self._store = store
        return store

    def search_docs(self, query: str, top_k: int = 4) -> list[dict[str, Any]]:
        cleaned = query.strip()
        if not cleaned:
            raise ToolError("search_docs query must not be empty.")
        k = max(1, min(int(top_k), 10))
        hits = self._get_store().search(cleaned, top_k=k)
        return [
            {
                "chunk_id": h.chunk_id,
                "doc_id": h.doc_id,
                "title": h.title,
                "owner_team": h.owner_team,
                "score": h.score,
                "text": h.text,
            }
            for h in hits
        ]

    def get_doc(self, doc_id: str) -> dict[str, Any]:
        cleaned = doc_id.strip().upper()
        if not cleaned:
            raise ToolError("get_doc doc_id must not be empty.")
        doc = get_policy_document_by_id(cleaned, docs_dir=self._docs_dir)
        if doc is None:
            raise NotFoundError(f"Policy document '{cleaned}' not found.", status_code=404)
        return {
            "doc_id": doc.doc_id,
            "title": doc.title,
            "owner_team": doc.owner_team,
            "effective_date": doc.effective_date,
            "version": doc.version,
            "body": doc.body,
        }


def _verify_mcp_auth_token(provided: str | None, expected: str) -> None:
    if not provided:
        return
    if not hmac.compare_digest(provided.encode("utf-8"), expected.encode("utf-8")):
        raise AuthError("Invalid MCP bearer token.", status_code=401)


def create_docs_mcp_server(
    docs_service: DocsService | None = None,
    settings: Settings | None = None,
) -> Any:
    """Build and return the official MCP SDK server exposing policy document tools."""
    from mcp.server.mcpserver import MCPServer

    cfg = settings or get_settings()
    service = docs_service or DocsService(settings=cfg)
    mcp = MCPServer("helpdeskgraph-docs")
    expected_token = cfg.MCP_AUTH_TOKEN.get_secret_value()

    @mcp.tool()
    async def search_docs(
        query: str,
        top_k: int = 4,
        mcp_token: str | None = None,
    ) -> dict[str, Any]:
        """Semantically search NorthstarCorp policy documents."""
        try:
            _verify_mcp_auth_token(mcp_token, expected_token)
            results = service.search_docs(query=query, top_k=top_k)
            return {"ok": True, "count": len(results), "results": results}
        except HelpdeskClientError as exc:
            return exc.to_tool_payload()

    @mcp.tool()
    async def get_doc(
        doc_id: str,
        mcp_token: str | None = None,
    ) -> dict[str, Any]:
        """Fetch a complete policy document by its stable ID (e.g. POL-001)."""
        try:
            _verify_mcp_auth_token(mcp_token, expected_token)
            doc = service.get_doc(doc_id)
            return {"ok": True, "doc": doc}
        except HelpdeskClientError as exc:
            return exc.to_tool_payload()

    return mcp


if __name__ == "__main__":
    server = create_docs_mcp_server()
    server.run()
