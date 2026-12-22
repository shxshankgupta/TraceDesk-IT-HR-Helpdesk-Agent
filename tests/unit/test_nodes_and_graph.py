"""Phase 5 unit tests: LangGraph nodes, graph paths, retries, and cassette record/replay."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel

from helpdeskgraph.clients.mcp_client import HelpdeskMCPClient
from helpdeskgraph.config import Settings
from helpdeskgraph.graph import run_agent
from helpdeskgraph.llm import HelpdeskLLM, MissingCassetteError
from helpdeskgraph.nodes.classify import classify_node
from helpdeskgraph.nodes.verify import verify_node
from helpdeskgraph.state import ClassificationResult, VerificationResult


class StubLLM:
    """Deterministic LLM stub supporting queued text and structured outputs."""

    def __init__(
        self,
        *,
        cls_result: ClassificationResult | None = None,
        drafts: list[str] | None = None,
        verifications: list[VerificationResult] | None = None,
    ) -> None:
        self.provider = "stub"
        self.model_name = "stub-model"
        self._cls = cls_result or ClassificationResult(
            intent="policy_question", rationale="stub"
        )
        self._drafts = list(drafts or ["Idle VPN disconnects after 4 hours [POL-001]."])
        self._verifications = list(
            verifications
            or [
                VerificationResult(
                    passed=True,
                    supported_by_context=True,
                    citations_valid=True,
                    tool_failures_disclosed=True,
                )
            ]
        )
        self.draft_calls = 0
        self.verify_calls = 0

    def generate_text(self, system_prompt: str, user_prompt: str, *, step: str = "generate") -> str:
        idx = min(self.draft_calls, len(self._drafts) - 1)
        self.draft_calls += 1
        return self._drafts[idx]

    def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: type[BaseModel],
        *,
        step: str = "structured",
    ) -> Any:
        if schema is ClassificationResult:
            return self._cls
        if schema is VerificationResult:
            idx = min(self.verify_calls, len(self._verifications) - 1)
            self.verify_calls += 1
            return self._verifications[idx]
        raise AssertionError(f"Unexpected schema: {schema}")


class FakeMCPClient(HelpdeskMCPClient):
    """In-memory stub MCP client for unit testing graph paths."""

    def __init__(self, responses: dict[str, dict[str, Any]]) -> None:
        self._responses = responses
        self.calls: list[tuple[str, dict[str, Any]]] = []

    async def call_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        self.calls.append((tool_name, arguments))
        return self._responses.get(tool_name, {"ok": True, "tool": tool_name})


def _test_settings() -> Settings:
    return Settings(
        TICKETS_API_KEY="test-api-key-1234",
        OAUTH_CLIENT_SECRET="test-oauth-secret-1234",
        MCP_AUTH_TOKEN="test-mcp-token-1234",
    )


def test_classify_node_returns_intent_and_trace() -> None:
    llm = StubLLM(
        cls_result=ClassificationResult(
            intent="ticket_status",
            ticket_id="TKT-1001",
            rationale="asks for ticket status",
        )
    )
    out = classify_node({"question": "Status of TKT-1001?"}, llm)
    assert out["intent"] == "ticket_status"
    assert out["classification"]["ticket_id"] == "TKT-1001"
    assert any("classify:" in t for t in out["trace"])


def test_verify_node_rejects_fabricated_doc_id() -> None:
    llm = StubLLM()
    out = verify_node(
        {
            "intent": "policy_question",
            "draft_answer": "See [POL-999] for details.",
            "citations": ["POL-999"],
            "retries": 0,
            "trace": [],
        },
        llm,
        valid_doc_ids={"POL-001", "POL-002"},
    )
    assert out["verification"]["passed"] is False
    assert out["verification"]["citations_valid"] is False
    assert out["retries"] == 1


@pytest.mark.asyncio
async def test_graph_policy_question_happy_path() -> None:
    llm = StubLLM()
    mcp = FakeMCPClient(
        {
            "search_docs": {
                "ok": True,
                "results": [
                    {
                        "chunk_id": "POL-001::0",
                        "doc_id": "POL-001",
                        "title": "VPN Policy",
                        "owner_team": "Network Engineering",
                        "score": 0.91,
                        "text": "Idle VPN sessions disconnect automatically after 4 hours.",
                    }
                ],
            }
        }
    )
    state = await run_agent("VPN idle timeout?", llm=llm, mcp_client=mcp)
    assert state["intent"] == "policy_question"
    assert "4 hours" in state["draft_answer"]
    assert "POL-001" in state["citations"]
    assert state["verification"]["passed"] is True


@pytest.mark.asyncio
async def test_graph_out_of_scope_refusal() -> None:
    llm = StubLLM(
        cls_result=ClassificationResult(intent="out_of_scope", rationale="weather query")
    )
    mcp = FakeMCPClient({})
    state = await run_agent("What is the weather in Tokyo?", llm=llm, mcp_client=mcp)
    assert state["intent"] == "out_of_scope"
    assert "cannot assist" in state["draft_answer"].lower()
    assert mcp.calls == []


@pytest.mark.asyncio
async def test_graph_retry_then_fail_returns_honest_fallback() -> None:
    always_fail = VerificationResult(
        passed=False,
        supported_by_context=False,
        citations_valid=True,
        tool_failures_disclosed=True,
        feedback="Claim not supported by chunks.",
    )
    llm = StubLLM(
        drafts=["Guess 1", "Guess 2", "Guess 3"],
        verifications=[always_fail, always_fail, always_fail],
    )
    mcp = FakeMCPClient({"search_docs": {"ok": True, "results": []}})
    state = await run_agent("Unknown policy?", llm=llm, mcp_client=mcp, max_retries=2)
    assert llm.verify_calls == 3
    assert state["draft_answer"].startswith("I could not confirm this")


@pytest.mark.asyncio
async def test_graph_hides_tool_failure_is_caught_by_verify_retry() -> None:
    llm = StubLLM(
        cls_result=ClassificationResult(
            intent="ticket_status", ticket_id="TKT-1001", rationale="ticket check"
        ),
        drafts=[
            "Ticket TKT-1001 is open and healthy.",  # hides failure!
            "I could not fetch TKT-1001 due to a 503 tool error.",
        ],
        verifications=[
            VerificationResult(
                passed=True,
                supported_by_context=True,
                citations_valid=True,
                tool_failures_disclosed=True,
            ),
            VerificationResult(
                passed=True,
                supported_by_context=True,
                citations_valid=True,
                tool_failures_disclosed=True,
            ),
        ],
    )
    mcp = FakeMCPClient(
        {
            "get_ticket": {
                "ok": False,
                "tool": "get_ticket",
                "error_type": "RetryableError",
                "error_code": "RETRYABLE_ERROR",
                "message": "Tickets API returned HTTP 503.",
            }
        }
    )
    state = await run_agent("Check TKT-1001", llm=llm, mcp_client=mcp)
    assert llm.draft_calls == 2
    assert "503" in state["draft_answer"]


def test_replay_mode_raises_on_missing_cassette(tmp_path: Path) -> None:
    llm = HelpdeskLLM(
        settings=_test_settings(),
        provider="groq",
        mode="replay",
        cassettes_dir=tmp_path,
    )
    with pytest.raises(MissingCassetteError):
        llm.generate_text("system", "never recorded", step="generate")


def test_cassette_key_normalizes_iso_timestamps() -> None:
    from helpdeskgraph.llm import compute_cassette_key

    k1 = compute_cassette_key(
        "openai/gpt-oss-20b",
        "sys",
        'ticket={"created_at": "2026-12-21T15:29:01.123456Z"}',
        "draft_r0",
    )
    k2 = compute_cassette_key(
        "openai/gpt-oss-20b",
        "sys",
        'ticket={"created_at": "2026-12-21T15:30:59.987654Z"}',
        "draft_r0",
    )
    assert k1 == k2
