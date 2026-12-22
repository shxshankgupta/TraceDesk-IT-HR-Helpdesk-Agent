"""LangGraph workflow assembly: classify -> retrieve -> act -> verify (with bounded retry loop)."""

from __future__ import annotations

from typing import Any

from langgraph.graph import END, START, StateGraph

from helpdeskgraph.clients.mcp_client import HelpdeskMCPClient
from helpdeskgraph.llm import LLMClientProtocol
from helpdeskgraph.nodes.act import act_node
from helpdeskgraph.nodes.classify import classify_node
from helpdeskgraph.nodes.retrieve import retrieve_node
from helpdeskgraph.nodes.verify import verify_node
from helpdeskgraph.state import AgentState


def build_graph(
    *,
    llm: LLMClientProtocol,
    mcp_client: HelpdeskMCPClient,
    max_retries: int = 2,
    valid_doc_ids: set[str] | None = None,
) -> Any:
    """Compile and return the HelpdeskGraph LangGraph runnable."""

    def _classify(state: AgentState) -> dict[str, Any]:
        return classify_node(state, llm)

    async def _retrieve(state: AgentState) -> dict[str, Any]:
        return await retrieve_node(state, mcp_client)

    async def _act(state: AgentState) -> dict[str, Any]:
        return await act_node(state, mcp_client, llm)

    def _verify(state: AgentState) -> dict[str, Any]:
        return verify_node(
            state,
            llm,
            max_retries=max_retries,
            valid_doc_ids=valid_doc_ids,
        )

    def _route_after_verify(state: AgentState) -> str:
        verification = state.get("verification") or {}
        if verification.get("passed"):
            return END
        # When retries exceeded max_retries or hit the fallback message, stop.
        draft = state.get("draft_answer", "")
        if draft.startswith("I could not confirm this"):
            return END
        retries = int(state.get("retries") or 0)
        if retries <= max_retries:
            return "act"
        return END

    workflow: StateGraph[AgentState] = StateGraph(AgentState)
    workflow.add_node("classify", _classify)
    workflow.add_node("retrieve", _retrieve)
    workflow.add_node("act", _act)
    workflow.add_node("verify", _verify)

    workflow.add_edge(START, "classify")
    workflow.add_edge("classify", "retrieve")
    workflow.add_edge("retrieve", "act")
    workflow.add_edge("act", "verify")
    workflow.add_conditional_edges(
        "verify",
        _route_after_verify,
        {"act": "act", END: END},
    )
    return workflow.compile()


async def run_agent(
    question: str,
    *,
    llm: LLMClientProtocol,
    mcp_client: HelpdeskMCPClient,
    max_retries: int = 2,
) -> AgentState:
    """Run HelpdeskGraph end-to-end on ``question`` and return the final state."""
    graph = build_graph(llm=llm, mcp_client=mcp_client, max_retries=max_retries)
    initial: AgentState = {
        "question": question,
        "retrieved_chunks": [],
        "ontology_facts": [],
        "tool_calls": [],
        "tool_results": [],
        "citations": [],
        "retries": 0,
        "error": None,
        "trace": [],
    }
    final_state: AgentState = await graph.ainvoke(initial)
    return final_state
