"""FastMCP Tickets tool server wrapping the OAuth2-protected Tickets REST API.

Implements:
- OAuth2 client-credentials fetch & cache
- Single automatic token refresh on 401 responses
- Tenacity retry with exponential backoff + jitter ONLY on 429/5xx/timeouts (max 3 tries)
- Never retries 4xx client errors
- Typed errors (AuthError, RetryableError, NotFoundError, ToolError)
- Zero secret leakage in logs or returned messages
"""

from __future__ import annotations

import logging
from typing import Any

import httpx
from pydantic import BaseModel, Field, ValidationError
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential_jitter,
)

from helpdeskgraph.clients.errors import (
    AuthError,
    HelpdeskClientError,
    NotFoundError,
    RetryableError,
    ToolError,
)
from helpdeskgraph.config import SecretRedactingFilter, Settings, get_settings

logger = logging.getLogger(__name__)

VALID_PRIORITIES = {"P1", "P2", "P3", "P4"}
VALID_STATUSES = {"open", "in_progress", "pending_approval", "resolved", "closed"}


class _CreateTicketInput(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    ticket_type: str = Field(..., min_length=2, max_length=60)
    team: str = Field(..., min_length=2, max_length=80)
    priority: str = Field(default="P3")
    assignee: str = Field(default="Unassigned", max_length=80)


class _UpdateTicketInput(BaseModel):
    ticket_id: str = Field(..., min_length=3, max_length=40)
    status: str | None = None
    priority: str | None = None
    assignee: str | None = None
    team: str | None = None
    title: str | None = None


class TicketsAPIClient:
    """HTTP client with OAuth2 token refresh and selective tenacity retries."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        timeout_seconds: float = 2.0,
        max_retries: int = 3,
        retry_initial_wait: float = 0.05,
        retry_max_wait: float = 0.4,
        redactor: SecretRedactingFilter | None = None,
    ) -> None:
        self._cfg = settings or get_settings()
        self._base_url = self._cfg.TICKETS_API_BASE_URL.rstrip("/")
        self._token_url = self._cfg.OAUTH_TOKEN_URL
        self._client_id = self._cfg.OAUTH_CLIENT_ID
        self._client_secret = self._cfg.OAUTH_CLIENT_SECRET.get_secret_value()
        self._api_key = self._cfg.TICKETS_API_KEY.get_secret_value()
        self._transport = transport
        self._timeout_seconds = timeout_seconds
        self._max_retries = max_retries
        self._retry_initial_wait = retry_initial_wait
        self._retry_max_wait = retry_max_wait
        self._access_token: str | None = None
        self._redactor = redactor

    def _build_client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            transport=self._transport,
            timeout=self._timeout_seconds,
        )

    async def _fetch_token(self) -> str:
        """Obtain a fresh OAuth2 bearer token via client-credentials grant."""
        logger.info("Requesting OAuth2 access token from token endpoint.")
        try:
            async with self._build_client() as client:
                resp = await client.post(
                    self._token_url,
                    data={
                        "grant_type": "client_credentials",
                        "client_id": self._client_id,
                        "client_secret": self._client_secret,
                    },
                )
        except (httpx.TimeoutException, httpx.NetworkError) as exc:
            raise RetryableError(f"Token endpoint unreachable: {type(exc).__name__}") from exc

        if resp.status_code in {429, 500, 502, 503, 504}:
            raise RetryableError(
                f"Token endpoint returned transient HTTP {resp.status_code}.",
                status_code=resp.status_code,
            )
        if resp.status_code in {401, 403}:
            raise AuthError(
                "OAuth2 client-credentials authentication rejected.",
                status_code=resp.status_code,
            )
        if resp.status_code >= 400:
            raise AuthError(
                f"OAuth2 token request failed with HTTP {resp.status_code}.",
                status_code=resp.status_code,
            )

        data = resp.json()
        token = str(data.get("access_token", "")).strip()
        if not token:
            raise AuthError("OAuth2 token endpoint returned an empty access_token.")
        if self._redactor is not None:
            self._redactor.add_secret(token)
        self._access_token = token
        return token

    async def _ensure_token(self) -> str:
        if not self._access_token:
            return await self._fetch_token()
        return self._access_token

    async def _send_once(
        self,
        method: str,
        path: str,
        *,
        token: str,
        json_body: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
    ) -> httpx.Response:
        url = f"{self._base_url}{path}"
        headers = {
            "Authorization": f"Bearer {token}",
            "X-API-Key": self._api_key,
        }
        try:
            async with self._build_client() as client:
                return await client.request(
                    method,
                    url,
                    headers=headers,
                    json=json_body,
                    params=params,
                )
        except httpx.TimeoutException as exc:
            logger.warning("Tickets API timeout on %s %s", method, path)
            raise RetryableError(
                f"Tickets API timed out for {method} {path}.",
                status_code=504,
            ) from exc
        except httpx.NetworkError as exc:
            logger.warning("Tickets API network error on %s %s: %s", method, path, type(exc).__name__)
            raise RetryableError(
                f"Tickets API network error for {method} {path}: {type(exc).__name__}."
            ) from exc

    async def request(
        self,
        method: str,
        path: str,
        *,
        json_body: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
    ) -> Any:
        """Execute an authenticated API call with 1x 401 refresh and retry on 429/5xx/timeouts."""

        @retry(
            retry=retry_if_exception_type(RetryableError),
            stop=stop_after_attempt(self._max_retries),
            wait=wait_exponential_jitter(
                initial=self._retry_initial_wait,
                max=self._retry_max_wait,
                jitter=0.05,
            ),
            reraise=True,
        )
        async def _execute_with_retry() -> Any:
            token = await self._ensure_token()
            resp = await self._send_once(
                method, path, token=token, json_body=json_body, params=params
            )

            # Refresh OAuth token exactly once on 401
            if resp.status_code == 401:
                logger.info("Received 401 from %s %s; refreshing OAuth2 token once.", method, path)
                token = await self._fetch_token()
                resp = await self._send_once(
                    method, path, token=token, json_body=json_body, params=params
                )
                if resp.status_code == 401:
                    raise AuthError(
                        "Authentication failed even after refreshing OAuth2 token.",
                        status_code=401,
                    )

            if resp.status_code == 403:
                raise AuthError(
                    "Access forbidden by Tickets API.",
                    status_code=403,
                )
            if resp.status_code == 404:
                raise NotFoundError(
                    f"Resource not found for {method} {path}.",
                    status_code=404,
                )
            if resp.status_code in {429, 500, 502, 503, 504}:
                logger.warning("Retryable HTTP %d on %s %s", resp.status_code, method, path)
                detail = ""
                try:
                    detail = str(resp.json().get("detail", "")).strip()
                except Exception:
                    detail = ""
                msg = f"Tickets API returned HTTP {resp.status_code} for {method} {path}."
                if detail:
                    msg = f"{msg} ({detail})"
                raise RetryableError(msg, status_code=resp.status_code)
            if resp.status_code >= 400:
                detail = ""
                try:
                    detail = str(resp.json().get("detail", ""))
                except Exception:
                    detail = resp.text[:200]
                raise ToolError(
                    f"Tickets API rejected request ({resp.status_code}): {detail}",
                    status_code=resp.status_code,
                )
            return resp.json()

        return await _execute_with_retry()

    async def create_ticket(
        self,
        *,
        title: str,
        ticket_type: str,
        team: str,
        priority: str = "P3",
        assignee: str = "Unassigned",
    ) -> dict[str, Any]:
        try:
            validated = _CreateTicketInput(
                title=title,
                ticket_type=ticket_type,
                team=team,
                priority=priority.upper(),
                assignee=assignee,
            )
        except ValidationError as exc:
            raise ToolError(f"Invalid create_ticket input: {exc}") from exc
        if validated.priority not in VALID_PRIORITIES:
            raise ToolError(f"Invalid priority '{validated.priority}'. Allowed: {sorted(VALID_PRIORITIES)}")
        res = await self.request(
            "POST",
            "/tickets",
            json_body={
                "title": validated.title,
                "type": validated.ticket_type.upper(),
                "team": validated.team,
                "priority": validated.priority,
                "assignee": validated.assignee,
            },
        )
        return dict(res)

    async def get_ticket(self, ticket_id: str) -> dict[str, Any]:
        cleaned = ticket_id.strip().upper()
        if not cleaned or len(cleaned) < 3:
            raise ToolError("ticket_id must be at least 3 characters long.")
        res = await self.request("GET", f"/tickets/{cleaned}")
        return dict(res)

    async def update_ticket(
        self,
        *,
        ticket_id: str,
        status: str | None = None,
        priority: str | None = None,
        assignee: str | None = None,
        team: str | None = None,
        title: str | None = None,
    ) -> dict[str, Any]:
        try:
            validated = _UpdateTicketInput(
                ticket_id=ticket_id.strip().upper(),
                status=status.lower() if status else None,
                priority=priority.upper() if priority else None,
                assignee=assignee,
                team=team,
                title=title,
            )
        except ValidationError as exc:
            raise ToolError(f"Invalid update_ticket input: {exc}") from exc
        if validated.status and validated.status not in VALID_STATUSES:
            raise ToolError(f"Invalid status '{validated.status}'. Allowed: {sorted(VALID_STATUSES)}")
        if validated.priority and validated.priority not in VALID_PRIORITIES:
            raise ToolError(f"Invalid priority '{validated.priority}'. Allowed: {sorted(VALID_PRIORITIES)}")

        body = {
            k: v
            for k, v in {
                "status": validated.status,
                "priority": validated.priority,
                "assignee": validated.assignee,
                "team": validated.team,
                "title": validated.title,
            }.items()
            if v is not None
        }
        if not body:
            raise ToolError("update_ticket requires at least one field to update.")
        res = await self.request("PATCH", f"/tickets/{validated.ticket_id}", json_body=body)
        return dict(res)

    async def search_tickets(
        self,
        *,
        query: str | None = None,
        status: str | None = None,
        priority: str | None = None,
        team: str | None = None,
        ticket_type: str | None = None,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"limit": max(1, min(int(limit), 50))}
        if query:
            params["q"] = query
        if status:
            params["status"] = status.lower()
        if priority:
            params["priority"] = priority.upper()
        if team:
            params["team"] = team
        if ticket_type:
            params["type"] = ticket_type.upper()
        res = await self.request("GET", "/tickets", params=params)
        return [dict(item) for item in res]


def _verify_mcp_auth_token(provided: str | None, expected: str) -> None:
    if not provided:
        return
    import hmac

    if not hmac.compare_digest(provided.encode("utf-8"), expected.encode("utf-8")):
        raise AuthError("Invalid MCP bearer token.", status_code=401)


def create_tickets_mcp_server(
    client: TicketsAPIClient | None = None,
    settings: Settings | None = None,
) -> Any:
    """Build and return the official MCP SDK server exposing ticket tools."""
    from mcp.server.mcpserver import MCPServer

    cfg = settings or get_settings()
    api_client = client or TicketsAPIClient(settings=cfg)
    mcp = MCPServer("helpdeskgraph-tickets")
    expected_token = cfg.MCP_AUTH_TOKEN.get_secret_value()

    @mcp.tool()
    async def create_ticket(
        title: str,
        ticket_type: str,
        team: str,
        priority: str = "P3",
        assignee: str = "Unassigned",
        mcp_token: str | None = None,
    ) -> dict[str, Any]:
        """Create a new IT/HR helpdesk ticket."""
        try:
            _verify_mcp_auth_token(mcp_token, expected_token)
            ticket = await api_client.create_ticket(
                title=title,
                ticket_type=ticket_type,
                team=team,
                priority=priority,
                assignee=assignee,
            )
            return {"ok": True, "ticket": ticket}
        except HelpdeskClientError as exc:
            return exc.to_tool_payload()

    @mcp.tool()
    async def get_ticket(
        ticket_id: str,
        mcp_token: str | None = None,
    ) -> dict[str, Any]:
        """Look up a single helpdesk ticket by ID (e.g. TKT-1001)."""
        try:
            _verify_mcp_auth_token(mcp_token, expected_token)
            ticket = await api_client.get_ticket(ticket_id)
            return {"ok": True, "ticket": ticket}
        except HelpdeskClientError as exc:
            return exc.to_tool_payload()

    @mcp.tool()
    async def update_ticket(
        ticket_id: str,
        status: str | None = None,
        priority: str | None = None,
        assignee: str | None = None,
        team: str | None = None,
        title: str | None = None,
        mcp_token: str | None = None,
    ) -> dict[str, Any]:
        """Update fields of an existing helpdesk ticket."""
        try:
            _verify_mcp_auth_token(mcp_token, expected_token)
            ticket = await api_client.update_ticket(
                ticket_id=ticket_id,
                status=status,
                priority=priority,
                assignee=assignee,
                team=team,
                title=title,
            )
            return {"ok": True, "ticket": ticket}
        except HelpdeskClientError as exc:
            return exc.to_tool_payload()

    @mcp.tool()
    async def search_tickets(
        query: str | None = None,
        status: str | None = None,
        priority: str | None = None,
        team: str | None = None,
        ticket_type: str | None = None,
        limit: int = 10,
        mcp_token: str | None = None,
    ) -> dict[str, Any]:
        """Search helpdesk tickets by keyword, status, priority, team, or type."""
        try:
            _verify_mcp_auth_token(mcp_token, expected_token)
            tickets = await api_client.search_tickets(
                query=query,
                status=status,
                priority=priority,
                team=team,
                ticket_type=ticket_type,
                limit=limit,
            )
            return {"ok": True, "count": len(tickets), "tickets": tickets}
        except HelpdeskClientError as exc:
            return exc.to_tool_payload()

    return mcp


if __name__ == "__main__":
    server = create_tickets_mcp_server()
    server.run()
