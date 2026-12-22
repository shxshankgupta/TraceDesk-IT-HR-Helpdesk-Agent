"""Retrieve node: fetches relevant policy chunks (RAG) and ontology facts (SPARQL)."""

from __future__ import annotations

from typing import Any

from helpdeskgraph.clients.mcp_client import HelpdeskMCPClient
from helpdeskgraph.ontology.queries import lookup_facts_for_question
from helpdeskgraph.state import AgentState


async def retrieve_node(
    state: AgentState,
    mcp_client: HelpdeskMCPClient,
    *,
    top_k: int = 5,
) -> dict[str, Any]:
    """Retrieve context based on classified intent.

    - ``policy_question``: RAG semantic search + ontology lookup
    - ``ontology_lookup``: SPARQL ontology lookup + supplemental RAG search
    - ``ticket_create`` / ``ticket_update``: ontology lookup for routing/SLA context
    - ``ticket_status`` / ``out_of_scope``: skip heavy retrieval
    """
    question = state.get("question", "")
    intent = state.get("intent", "policy_question")
    trace = list(state.get("trace") or [])
    retrieved_chunks: list[dict[str, Any]] = []
    ontology_facts: list[dict[str, str]] = []
    error = state.get("error")

    if intent == "out_of_scope":
        trace.append("retrieve: skipped (out_of_scope)")
        return {
            "retrieved_chunks": [],
            "ontology_facts": [],
            "trace": trace,
        }

    if intent in {"policy_question", "ontology_lookup"}:
        ontology_facts = lookup_facts_for_question(question)
        trace.append(f"retrieve: ontology_facts={len(ontology_facts)}")

        rag_k = top_k
        res = await mcp_client.call_tool("search_docs", {"query": question, "top_k": rag_k})
        if res.get("ok"):
            retrieved_chunks = list(res.get("results") or [])
            doc_ids = sorted({str(c.get("doc_id", "")) for c in retrieved_chunks if c.get("doc_id")})
            trace.append(f"retrieve: rag_chunks={len(retrieved_chunks)} docs={doc_ids}")
        else:
            err_msg = str(res.get("message", "Document search failed"))
            error = f"search_docs failed: {err_msg}"
            trace.append(f"retrieve: ERROR search_docs ({res.get('error_type')})")

    elif intent in {"ticket_create", "ticket_update"}:
        ontology_facts = lookup_facts_for_question(question)
        trace.append(f"retrieve: ontology_facts={len(ontology_facts)} (ticket context)")
    else:
        trace.append(f"retrieve: skipped RAG (intent={intent})")

    return {
        "retrieved_chunks": retrieved_chunks,
        "ontology_facts": ontology_facts,
        "error": error,
        "trace": trace,
    }
