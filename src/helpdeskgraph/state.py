"""Typed state definition and structured output schemas for HelpdeskGraph."""

from __future__ import annotations

from typing import Any, Literal, TypedDict

from pydantic import BaseModel, Field

IntentType = Literal[
    "policy_question",
    "ticket_create",
    "ticket_status",
    "ticket_update",
    "ontology_lookup",
    "out_of_scope",
]


class ClassificationResult(BaseModel):
    """Structured JSON output schema for the ``classify`` node."""

    intent: IntentType = Field(..., description="Classified user intent.")
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    rationale: str = Field(..., min_length=1)
    ticket_id: str | None = Field(default=None, description="Extracted ticket ID such as TKT-1001.")
    ticket_title: str | None = Field(default=None, description="Proposed title for ticket creation.")
    ticket_type: str | None = Field(default=None, description="Canonical ticket type code.")
    team: str | None = Field(default=None, description="Owning team name.")
    priority: str | None = Field(default=None, description="Priority P1|P2|P3|P4 if stated.")
    new_status: str | None = Field(default=None, description="Target status for ticket updates.")
    search_query: str | None = Field(default=None, description="Keyword query for ticket search.")


class VerificationResult(BaseModel):
    """Structured JSON output schema for the ``verify`` node."""

    passed: bool = Field(..., description="True iff answer is fully grounded and honest.")
    supported_by_context: bool = Field(..., description="Every factual claim is backed by retrieved data or tool results.")
    citations_valid: bool = Field(..., description="Every cited doc ID exists in the real policy corpus.")
    tool_failures_disclosed: bool = Field(..., description="No tool failure was hidden or invented around.")
    feedback: str = Field(default="", description="Actionable correction feedback when passed=False.")


class AgentState(TypedDict, total=False):
    """LangGraph shared state flowing across classify -> retrieve -> act -> verify."""

    question: str
    intent: IntentType
    classification: dict[str, Any]
    retrieved_chunks: list[dict[str, Any]]
    ontology_facts: list[dict[str, str]]
    tool_calls: list[dict[str, Any]]
    tool_results: list[dict[str, Any]]
    draft_answer: str
    citations: list[str]
    verification: dict[str, Any]
    retries: int
    error: str | None
    trace: list[str]
