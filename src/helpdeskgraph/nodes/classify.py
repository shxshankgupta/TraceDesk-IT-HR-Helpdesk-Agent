"""Classify node: assigns user intent and extracts structured ticket parameters."""

from __future__ import annotations

from typing import Any

from helpdeskgraph.llm import LLMClientProtocol
from helpdeskgraph.state import AgentState, ClassificationResult

CLASSIFY_SYSTEM_PROMPT = """You are the intent classifier for NorthstarCorp's IT & HR helpdesk assistant (HelpdeskGraph).
Classify the user's request into exactly ONE intent:
- policy_question: questions about company policies, limits, durations, caps, deadlines, approval rules, SEV-1/SEV-2 incident response SLAs, or multi-step questions combining a policy detail with team ownership (VPN, laptop, password, access, leave, expenses, security, software, onboarding, remote work, travel, badges, cloud, releases, backups, contractors, training, on-call, AI tools, referrals, databases, offboarding).
- ticket_create: user asks to open, create, submit, or file a new IT/HR ticket.
- ticket_status: user asks to check status, assigned team, assignee, priority, or details of ANY specific ticket ID (e.g. TKT-1001, TKT-1003) OR asks to search existing tickets.
- ticket_update: user asks to update, change status/priority/assignee, or close an existing ticket.
- ontology_lookup: PURE structured org lookups ONLY (no policy numbers/deadlines and no specific TKT-XXXX ID): which team owns a named system, SLA hours for priority P1/P2/P3/P4, escalation path for a ticket type, which ticket types a team handles, or which roles a policy ID applies to.
- out_of_scope: unrelated requests (weather, sports, cooking, jokes, general programming puzzles, stock prices, personal errands).

Disambiguation rules:
- If the question mentions a specific ticket ID like TKT-1003 and asks who it is assigned to, choose ticket_status (NOT ontology_lookup).
- If the question asks BOTH a policy detail AND a system owner/team (e.g. "How long is contractor VPN valid and which team owns GlobalProtect VPN?"), choose policy_question (NOT ontology_lookup).
- If the question mentions SEV-1 / SEV-2 security incident acknowledgment SLA, choose policy_question (NOT ontology_lookup).

When applicable, extract:
- ticket_id (uppercase, e.g. TKT-1001)
- ticket_title, ticket_type (one of VPN_ISSUE, HARDWARE_REQUEST, SOFTWARE_LICENSE, PASSWORD_RESET, ACCESS_REQUEST, SECURITY_INCIDENT, HR_LEAVE, EXPENSE_CLAIM, CLOUD_RESOURCE, ONBOARDING, OFFBOARDING, DATABASE_ACCESS, FACILITIES_REQUEST, EMAIL_SLACK, CHANGE_REQUEST, VENDOR_ACCESS), team, priority (P1|P2|P3|P4), new_status (open|in_progress|pending_approval|resolved|closed), search_query.

Never invent ticket IDs. Leave fields null if not mentioned."""


def classify_node(state: AgentState, llm: LLMClientProtocol) -> dict[str, Any]:
    """Classify the incoming question using structured JSON output."""
    question = state.get("question", "").strip()
    trace = list(state.get("trace") or [])
    result: ClassificationResult = llm.generate_structured(
        CLASSIFY_SYSTEM_PROMPT,
        f"User question: {question}",
        ClassificationResult,
        step="classify",
    )
    trace.append(f"classify: intent={result.intent} (confidence={result.confidence:.2f})")
    return {
        "intent": result.intent,
        "classification": result.model_dump(),
        "trace": trace,
    }
