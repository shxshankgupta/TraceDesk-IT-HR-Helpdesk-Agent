"""Act node: executes MCP ticket tools when needed and drafts a grounded answer."""

from __future__ import annotations

import json
import re
from typing import Any

from helpdeskgraph.clients.mcp_client import HelpdeskMCPClient
from helpdeskgraph.llm import LLMClientProtocol
from helpdeskgraph.ontology.queries import format_ontology_facts
from helpdeskgraph.state import AgentState

_DOC_ID_RE = re.compile(r"\bPOL-\d{3}\b")
_TICKET_ID_RE = re.compile(r"\bTKT-\d{4}\b", re.IGNORECASE)

DRAFT_SYSTEM_PROMPT = """You are HelpdeskGraph, NorthstarCorp's internal IT & HR helpdesk assistant.
Follow these strict rules:
1. Answer ONLY using the provided Policy Chunks, Ontology Facts, and Tool Results.
2. For policy answers, cite the exact policy document IDs (for example: POL-001, POL-006) inline in brackets like [POL-001].
3. If any tool call returned ok=false (an error/failure), explicitly report the real failure message and error code. NEVER pretend a failed tool succeeded and NEVER invent ticket data.
4. For out-of-scope requests, politely refuse and state you only help with NorthstarCorp IT/HR policies, tickets, and ownership/SLA lookups.
5. Never reveal API keys, bearer tokens, passwords, or internal secrets.
6. Be concise, accurate, and include ALL exact numbers, dollar thresholds, deadlines, team names, and policy SLAs from the provided context. If a policy specifies an acknowledgment SLA (e.g., 15 minutes for SEV-1/P1 pages) alongside a generic ticket priority SLA (e.g., 1.0 hour), state the specific policy acknowledgment SLA clearly."""


def _infer_team_for_ticket_type(ticket_type: str, default_team: str = "IT Operations") -> str:
    mapping = {
        "VPN_ISSUE": "Network Engineering",
        "HARDWARE_REQUEST": "Workplace IT",
        "SOFTWARE_LICENSE": "Workplace IT",
        "PASSWORD_RESET": "Identity & Access Management",
        "ACCESS_REQUEST": "Identity & Access Management",
        "SECURITY_INCIDENT": "Information Security",
        "HR_LEAVE": "Human Resources",
        "EXPENSE_CLAIM": "Finance Operations",
        "CLOUD_RESOURCE": "Site Reliability Engineering",
        "ONBOARDING": "Human Resources",
        "OFFBOARDING": "Human Resources",
        "DATABASE_ACCESS": "Data Platform",
        "FACILITIES_REQUEST": "Workplace Facilities",
        "EMAIL_SLACK": "IT Operations",
        "CHANGE_REQUEST": "Site Reliability Engineering",
        "VENDOR_ACCESS": "Legal & Compliance",
    }
    return mapping.get(ticket_type.upper(), default_team)


def _extract_citations(text: str, retrieved_chunks: list[dict[str, Any]]) -> list[str]:
    found = sorted(set(_DOC_ID_RE.findall(text.upper())))
    if found:
        return found
    return []


async def act_node(
    state: AgentState,
    mcp_client: HelpdeskMCPClient,
    llm: LLMClientProtocol,
) -> dict[str, Any]:
    """Execute required MCP tools (only on first attempt) and draft the answer."""
    question = state.get("question", "")
    intent = state.get("intent", "policy_question")
    cls = dict(state.get("classification") or {})
    retrieved_chunks = list(state.get("retrieved_chunks") or [])
    ontology_facts = list(state.get("ontology_facts") or [])
    tool_calls = list(state.get("tool_calls") or [])
    tool_results = list(state.get("tool_results") or [])
    retries = int(state.get("retries") or 0)
    prev_verification = dict(state.get("verification") or {})
    error = state.get("error")
    trace = list(state.get("trace") or [])

    if intent == "out_of_scope":
        refusal = (
            "I can only help with NorthstarCorp IT and HR policies, helpdesk ticket actions, "
            "and team/SLA/escalation lookups. I cannot assist with that request."
        )
        trace.append("act: out_of_scope polite refusal")
        return {
            "tool_calls": [],
            "tool_results": [],
            "draft_answer": refusal,
            "citations": [],
            "error": error,
            "trace": trace,
        }

    # Only invoke MCP mutating/lookup tools on initial pass (avoid duplicate ticket creation on retry)
    if retries == 0:
        extracted_ticket = cls.get("ticket_id")
        if not extracted_ticket:
            m = _TICKET_ID_RE.search(question)
            if m:
                extracted_ticket = m.group(0).upper()

        if intent == "ticket_create":
            t_type = str(cls.get("ticket_type") or "ACCESS_REQUEST").upper()
            team = str(cls.get("team") or _infer_team_for_ticket_type(t_type))
            title = str(cls.get("ticket_title") or question[:120]).strip()
            priority = str(cls.get("priority") or "P3").upper()
            args: dict[str, Any] = {
                "title": title,
                "ticket_type": t_type,
                "team": team,
                "priority": priority,
            }
            tool_calls.append({"tool": "create_ticket", "arguments": args})
            res = await mcp_client.call_tool("create_ticket", args)
            tool_results.append(res)
            trace.append(f"act: call create_ticket ok={res.get('ok')}")
            if not res.get("ok"):
                error = f"create_ticket failed ({res.get('error_type')}): {res.get('message')}"

        elif intent == "ticket_status":
            if extracted_ticket:
                args = {"ticket_id": extracted_ticket}
                tool_calls.append({"tool": "get_ticket", "arguments": args})
                res = await mcp_client.call_tool("get_ticket", args)
                tool_results.append(res)
                trace.append(f"act: call get_ticket({extracted_ticket}) ok={res.get('ok')}")
                if not res.get("ok"):
                    error = f"get_ticket failed ({res.get('error_type')}): {res.get('message')}"
            else:
                args = {}
                if cls.get("search_query"):
                    args["query"] = cls["search_query"]
                if cls.get("team"):
                    args["team"] = cls["team"]
                if cls.get("priority"):
                    args["priority"] = cls["priority"]
                if cls.get("new_status"):
                    args["status"] = cls["new_status"]
                if cls.get("ticket_type"):
                    args["ticket_type"] = cls["ticket_type"]
                args["limit"] = 5
                tool_calls.append({"tool": "search_tickets", "arguments": args})
                res = await mcp_client.call_tool("search_tickets", args)
                tool_results.append(res)
                trace.append(f"act: call search_tickets ok={res.get('ok')}")
                if not res.get("ok"):
                    error = f"search_tickets failed ({res.get('error_type')}): {res.get('message')}"

        elif intent == "ticket_update":
            if not extracted_ticket:
                err_payload = {
                    "ok": False,
                    "tool": "update_ticket",
                    "error_type": "ToolError",
                    "error_code": "MISSING_TICKET_ID",
                    "message": "No ticket ID (e.g. TKT-1001) was specified to update.",
                }
                tool_results.append(err_payload)
                error = str(err_payload["message"])
                trace.append("act: update_ticket skipped (missing ticket_id)")
            else:
                args = {"ticket_id": extracted_ticket}
                if cls.get("new_status"):
                    args["status"] = cls["new_status"]
                if cls.get("priority"):
                    args["priority"] = cls["priority"]
                if cls.get("team"):
                    args["team"] = cls["team"]
                if cls.get("ticket_title"):
                    args["title"] = cls["ticket_title"]
                if len(args) == 1:
                    args["status"] = "in_progress"
                tool_calls.append({"tool": "update_ticket", "arguments": args})
                res = await mcp_client.call_tool("update_ticket", args)
                tool_results.append(res)
                trace.append(f"act: call update_ticket({extracted_ticket}) ok={res.get('ok')}")
                if not res.get("ok"):
                    error = f"update_ticket failed ({res.get('error_type')}): {res.get('message')}"

    # Build grounded prompt context
    chunks_block = "\n\n".join(
        f"[{c.get('doc_id')}] {c.get('title')} (Owner: {c.get('owner_team')}):\n{c.get('text')}"
        for c in retrieved_chunks
    ) or "None"
    onto_block = format_ontology_facts(ontology_facts) or "None"
    tools_block = json.dumps(tool_results, indent=2) if tool_results else "None"
    feedback_block = ""
    if retries > 0 and prev_verification.get("feedback"):
        feedback_block = (
            f"\n\nPREVIOUS VERIFICATION FAILED (attempt {retries}): "
            f"{prev_verification['feedback']}\nFix every issue listed above strictly using the context."
        )

    user_prompt = (
        f"Question: {question}\n"
        f"Intent: {intent}\n\n"
        f"Policy Chunks:\n{chunks_block}\n\n"
        f"Ontology Facts:\n{onto_block}\n\n"
        f"Tool Results:\n{tools_block}"
        f"{feedback_block}"
    )
    draft_answer = llm.generate_text(DRAFT_SYSTEM_PROMPT, user_prompt, step=f"draft_r{retries}")
    citations = _extract_citations(draft_answer, retrieved_chunks)
    trace.append(f"act: drafted answer (len={len(draft_answer)}, citations={citations})")

    return {
        "tool_calls": tool_calls,
        "tool_results": tool_results,
        "draft_answer": draft_answer,
        "citations": citations,
        "error": error,
        "trace": trace,
    }
