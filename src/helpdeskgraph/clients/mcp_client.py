"""Unified MCP client used by the LangGraph agent to invoke ticket and doc tools."""

from __future__ import annotations

import logging
from typing import Any

from helpdeskgraph.clients.errors import (
    HelpdeskClientError,
    ToolError,
)
from helpdeskgraph.config import Settings, get_settings
from helpdeskgraph.mcp_servers.docs_server import DocsService
from helpdeskgraph.mcp_servers.tickets_server import TicketsAPIClient

logger = logging.getLogger(__name__)


class HelpdeskMCPClient:
    """Single facade for calling HelpdeskGraph MCP tools (tickets + docs).

    Translates all client failures into structured, secret-free dictionaries
    with ``ok=False``, ``error_type``, ``error_code``, and ``message`` so the
    LangGraph agent can report real tool failures accurately without inventing data.
    """

    def __init__(
        self,
        *,
        tickets_client: TicketsAPIClient | None = None,
        docs_service: DocsService | None = None,
        settings: Settings | None = None,
    ) -> None:
        self._cfg = settings or get_settings()
        self._tickets = tickets_client or TicketsAPIClient(settings=self._cfg)
        self._docs = docs_service or DocsService(settings=self._cfg)

    async def call_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Dispatch ``tool_name`` with ``arguments`` and return a normalized result dict."""
        logger.info("Calling MCP tool: %s (keys=%s)", tool_name, sorted(arguments.keys()))
        try:
            if tool_name == "create_ticket":
                ticket = await self._tickets.create_ticket(
                    title=str(arguments.get("title", "")),
                    ticket_type=str(arguments.get("ticket_type", "ACCESS_REQUEST")),
                    team=str(arguments.get("team", "IT Operations")),
                    priority=str(arguments.get("priority", "P3")),
                    assignee=str(arguments.get("assignee", "Unassigned")),
                )
                return {"ok": True, "tool": tool_name, "ticket": ticket}

            if tool_name == "get_ticket":
                ticket = await self._tickets.get_ticket(str(arguments.get("ticket_id", "")))
                return {"ok": True, "tool": tool_name, "ticket": ticket}

            if tool_name == "update_ticket":
                ticket = await self._tickets.update_ticket(
                    ticket_id=str(arguments.get("ticket_id", "")),
                    status=arguments.get("status"),
                    priority=arguments.get("priority"),
                    assignee=arguments.get("assignee"),
                    team=arguments.get("team"),
                    title=arguments.get("title"),
                )
                return {"ok": True, "tool": tool_name, "ticket": ticket}

            if tool_name == "search_tickets":
                tickets = await self._tickets.search_tickets(
                    query=arguments.get("query"),
                    status=arguments.get("status"),
                    priority=arguments.get("priority"),
                    team=arguments.get("team"),
                    ticket_type=arguments.get("ticket_type"),
                    limit=int(arguments.get("limit", 10)),
                )
                return {
                    "ok": True,
                    "tool": tool_name,
                    "count": len(tickets),
                    "tickets": tickets,
                }

            if tool_name == "search_docs":
                results = self._docs.search_docs(
                    query=str(arguments.get("query", "")),
                    top_k=int(arguments.get("top_k", 4)),
                )
                return {
                    "ok": True,
                    "tool": tool_name,
                    "count": len(results),
                    "results": results,
                }

            if tool_name == "get_doc":
                doc = self._docs.get_doc(str(arguments.get("doc_id", "")))
                return {"ok": True, "tool": tool_name, "doc": doc}

            raise ToolError(f"Unknown MCP tool: {tool_name}")

        except HelpdeskClientError as exc:
            logger.warning("MCP tool '%s' failed: %s (%s)", tool_name, type(exc).__name__, exc.message)
            payload = exc.to_tool_payload()
            payload["tool"] = tool_name
            return payload
        except Exception as exc:
            logger.exception("Unexpected error in MCP tool '%s': %s", tool_name, type(exc).__name__)
            return {
                "ok": False,
                "tool": tool_name,
                "error_type": type(exc).__name__,
                "error_code": "INTERNAL_ERROR",
                "status_code": None,
                "message": f"Unexpected tool failure ({type(exc).__name__}): {exc}",
            }
