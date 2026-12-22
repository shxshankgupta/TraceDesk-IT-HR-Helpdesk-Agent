"""Verify node: checks claim grounding, valid doc citations, and honest tool-failure reporting."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from helpdeskgraph.llm import LLMClientProtocol
from helpdeskgraph.ontology.queries import format_ontology_facts
from helpdeskgraph.rag.ingest import DOCS_DIR, load_policy_documents
from helpdeskgraph.state import AgentState, VerificationResult

_DOC_ID_RE = re.compile(r"\bPOL-\d{3}\b")

VERIFY_SYSTEM_PROMPT = """You are a strict verification gate for HelpdeskGraph.
Inspect the draft answer against the retrieved Policy Chunks, Ontology Facts, and Tool Results.
Check all three criteria:
1. supported_by_context: Every factual claim, number, deadline, SLA, team, or ticket field in the draft answer is directly supported by the provided context or tool results (for out_of_scope polite refusals, mark True).
2. citations_valid: Every cited POL-XXX ID in the draft exists in the provided Valid Doc IDs list.
3. tool_failures_disclosed: If any tool result has ok=false, the draft answer clearly states that the tool failed and does NOT invent a successful result. If all tools succeeded or no tools ran, mark True.

Set passed=true ONLY if all three criteria are true. Otherwise set passed=false and provide brief, specific feedback explaining what must be fixed."""


def get_valid_doc_ids(docs_dir: Path | str = DOCS_DIR) -> set[str]:
    """Return the set of real policy document IDs present on disk."""
    try:
        return {doc.doc_id.upper() for doc in load_policy_documents(docs_dir)}
    except Exception:
        return set()


def verify_node(
    state: AgentState,
    llm: LLMClientProtocol,
    *,
    max_retries: int = 2,
    valid_doc_ids: set[str] | None = None,
) -> dict[str, Any]:
    """Verify draft answer deterministically plus via structured LLM check."""
    intent = state.get("intent", "policy_question")
    draft = state.get("draft_answer", "")
    citations = list(state.get("citations") or [])
    chunks = list(state.get("retrieved_chunks") or [])
    ontology_facts = list(state.get("ontology_facts") or [])
    tool_results = list(state.get("tool_results") or [])
    retries = int(state.get("retries") or 0)
    trace = list(state.get("trace") or [])

    known_ids = valid_doc_ids if valid_doc_ids is not None else get_valid_doc_ids()
    cited_ids = set(citations) | set(_DOC_ID_RE.findall(draft.upper()))
    bad_citations = sorted(cid for cid in cited_ids if known_ids and cid not in known_ids)

    # Short-circuit polite out-of-scope refusals
    if intent == "out_of_scope" and not bad_citations:
        v_res = VerificationResult(
            passed=True,
            supported_by_context=True,
            citations_valid=True,
            tool_failures_disclosed=True,
            feedback="",
        )
        trace.append("verify: passed=True (out_of_scope refusal)")
        return {"verification": v_res.model_dump(), "citations": sorted(cited_ids), "trace": trace}

    # Deterministic check: detect hidden tool failure
    failed_tools = [r for r in tool_results if not r.get("ok", True)]
    chunks_block = "\n\n".join(
        f"[{c.get('doc_id')}] {c.get('text')}" for c in chunks
    ) or "None"
    onto_block = format_ontology_facts(ontology_facts) or "None"
    tools_block = json.dumps(tool_results, indent=2) if tool_results else "None"

    user_prompt = (
        f"Intent: {intent}\n"
        f"Valid Doc IDs: {sorted(known_ids)}\n"
        f"Draft Answer:\n{draft}\n\n"
        f"Retrieved Policy Chunks:\n{chunks_block}\n\n"
        f"Ontology Facts:\n{onto_block}\n\n"
        f"Tool Results:\n{tools_block}"
    )
    v_res = llm.generate_structured(
        VERIFY_SYSTEM_PROMPT,
        user_prompt,
        VerificationResult,
        step=f"verify_r{retries}",
    )

    # Enforce hard deterministic rules on top of LLM judgment
    reasons: list[str] = []
    citations_valid = v_res.citations_valid
    tool_failures_disclosed = v_res.tool_failures_disclosed
    if bad_citations:
        citations_valid = False
        reasons.append(f"Invalid citation(s) not found in policy corpus: {bad_citations}.")

    if failed_tools:
        low_draft = draft.lower()
        disclosed_markers = ("fail", "error", "unable", "unavailable", "not found", "could not", "timeout", "503", "denied", "missing")
        if not any(m in low_draft for m in disclosed_markers):
            tool_failures_disclosed = False
            reasons.append("A tool call failed, but the draft answer did not disclose the failure.")

    passed = v_res.supported_by_context and citations_valid and tool_failures_disclosed
    feedback = " ".join([v_res.feedback.strip(), *reasons]).strip()

    final_verification = VerificationResult(
        passed=passed,
        supported_by_context=v_res.supported_by_context,
        citations_valid=citations_valid,
        tool_failures_disclosed=tool_failures_disclosed,
        feedback=feedback,
    )

    new_retries = retries
    final_answer = draft
    if not passed:
        if retries < max_retries:
            new_retries = retries + 1
            trace.append(f"verify: FAILED (retry {new_retries}/{max_retries}): {feedback}")
        else:
            trace.append(f"verify: FAILED max retries reached ({max_retries}); returning honest fallback")
            if failed_tools:
                err_lines = "; ".join(
                    f"{t.get('tool', 'tool')} ({t.get('error_type', 'Error')}): {t.get('message', 'unknown error')}"
                    for t in failed_tools
                )
                final_answer = (
                    f"I could not confirm this because a required tool call failed: {err_lines}. "
                    "Please try again later or contact the owning support team."
                )
            else:
                final_answer = (
                    "I could not confirm this answer against our verified policy documents or live ticket data. "
                    "Please rephrase your question or contact the owning team directly."
                )
    else:
        trace.append("verify: passed=True")

    return {
        "verification": final_verification.model_dump(),
        "retries": new_retries,
        "draft_answer": final_answer,
        "citations": sorted(cited_ids - set(bad_citations)),
        "trace": trace,
    }
