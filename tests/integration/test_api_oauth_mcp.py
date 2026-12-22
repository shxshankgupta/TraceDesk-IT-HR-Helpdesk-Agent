"""Phase 4 integration tests: REST API + OAuth2 + retries + typed errors + log hygiene."""

from __future__ import annotations

import logging
from pathlib import Path

import httpx
import pytest

from helpdeskgraph.clients.errors import NotFoundError, RetryableError, ToolError
from helpdeskgraph.config import SecretRedactingFilter, Settings
from helpdeskgraph.mcp_servers.docs_server import DocsService
from helpdeskgraph.mcp_servers.tickets_server import TicketsAPIClient
from helpdeskgraph.rest.tickets_api import create_tickets_app


def _make_settings() -> Settings:
    return Settings(
        TICKETS_API_KEY="it-api-key-super-secret",
        OAUTH_CLIENT_ID="test-client",
        OAUTH_CLIENT_SECRET="it-oauth-secret-super-secret",
        MCP_AUTH_TOKEN="it-mcp-token-super-secret",
        TICKETS_API_BASE_URL="http://testserver",
        OAUTH_TOKEN_URL="http://testserver/oauth/token",
    )


@pytest.mark.asyncio
async def test_mcp_client_success_crud_and_search(tmp_path: Path) -> None:
    cfg = _make_settings()
    app = create_tickets_app(settings=cfg, db_path=tmp_path / "t.db")
    transport = httpx.ASGITransport(app=app)
    client = TicketsAPIClient(settings=cfg, transport=transport, retry_initial_wait=0.01)

    created = await client.create_ticket(
        title="VPN cert expired on Linux",
        ticket_type="VPN_ISSUE",
        team="Network Engineering",
        priority="P2",
    )
    assert created["id"].startswith("TKT-")
    assert created["status"] == "open"

    fetched = await client.get_ticket(created["id"])
    assert fetched["title"] == "VPN cert expired on Linux"

    updated = await client.update_ticket(ticket_id=created["id"], status="in_progress")
    assert updated["status"] == "in_progress"

    results = await client.search_tickets(query="cert expired", limit=5)
    assert any(r["id"] == created["id"] for r in results)


@pytest.mark.asyncio
async def test_401_refreshes_oauth_token_once_and_succeeds(tmp_path: Path) -> None:
    cfg = _make_settings()
    app = create_tickets_app(settings=cfg, db_path=tmp_path / "t.db")
    transport = httpx.ASGITransport(app=app)
    client = TicketsAPIClient(settings=cfg, transport=transport, retry_initial_wait=0.01)

    # First call fetches a token and succeeds
    first = await client.get_ticket("TKT-1001")
    assert first["id"] == "TKT-1001"
    old_token = client._access_token

    # Revoke all tokens server-side to force a 401 on the next call
    app.state.token_store.revoke_all()

    second = await client.get_ticket("TKT-1001")
    assert second["id"] == "TKT-1001"
    assert client._access_token is not None
    assert client._access_token != old_token


@pytest.mark.asyncio
async def test_503_then_retry_then_success(tmp_path: Path) -> None:
    cfg = _make_settings()
    app = create_tickets_app(settings=cfg, db_path=tmp_path / "t.db")
    base_transport = httpx.ASGITransport(app=app)
    attempts = {"count": 0}

    class FlakyTransport(httpx.AsyncBaseTransport):
        async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
            if request.url.path.startswith("/tickets"):
                attempts["count"] += 1
                if attempts["count"] <= 2:
                    return httpx.Response(503, json={"detail": "transient outage"})
            return await base_transport.handle_async_request(request)

    client = TicketsAPIClient(
        settings=cfg,
        transport=FlakyTransport(),
        max_retries=3,
        retry_initial_wait=0.01,
        retry_max_wait=0.05,
    )
    ticket = await client.get_ticket("TKT-1001")
    assert ticket["id"] == "TKT-1001"
    assert attempts["count"] == 3


@pytest.mark.asyncio
async def test_503_forever_raises_typed_retryable_error(tmp_path: Path) -> None:
    cfg = _make_settings()
    app = create_tickets_app(
        settings=cfg, db_path=tmp_path / "t.db", failure_injection="503"
    )
    transport = httpx.ASGITransport(app=app)
    client = TicketsAPIClient(
        settings=cfg,
        transport=transport,
        max_retries=3,
        retry_initial_wait=0.01,
        retry_max_wait=0.05,
    )
    with pytest.raises(RetryableError) as exc_info:
        await client.get_ticket("TKT-1001")
    assert exc_info.value.status_code == 503


@pytest.mark.asyncio
async def test_404_raises_not_found_and_4xx_never_retried(tmp_path: Path) -> None:
    cfg = _make_settings()
    app = create_tickets_app(settings=cfg, db_path=tmp_path / "t.db")
    base_transport = httpx.ASGITransport(app=app)
    calls = {"tickets": 0}

    class CountingTransport(httpx.AsyncBaseTransport):
        async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
            if request.url.path.startswith("/tickets"):
                calls["tickets"] += 1
            return await base_transport.handle_async_request(request)

    client = TicketsAPIClient(
        settings=cfg,
        transport=CountingTransport(),
        max_retries=3,
        retry_initial_wait=0.01,
    )
    with pytest.raises(NotFoundError):
        await client.get_ticket("TKT-9999")
    assert calls["tickets"] == 1  # never retried

    with pytest.raises(ToolError):
        await client.create_ticket(
            title="Bad priority",
            ticket_type="VPN_ISSUE",
            team="Network Engineering",
            priority="P9",
        )


@pytest.mark.asyncio
async def test_no_secret_appears_in_logs(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    cfg = _make_settings()
    redactor = SecretRedactingFilter(secrets=cfg.secret_values())
    root = logging.getLogger()
    root.addFilter(redactor)
    try:
        app = create_tickets_app(settings=cfg, db_path=tmp_path / "t.db")
        transport = httpx.ASGITransport(app=app)
        client = TicketsAPIClient(
            settings=cfg,
            transport=transport,
            retry_initial_wait=0.01,
            redactor=redactor,
        )
        with caplog.at_level(logging.DEBUG):
            await client.get_ticket("TKT-1001")
            app.state.token_store.revoke_all()
            await client.get_ticket("TKT-1002")

        all_logs = caplog.text
        for secret in cfg.secret_values():
            assert secret not in all_logs
        if client._access_token:
            assert client._access_token not in all_logs
    finally:
        root.removeFilter(redactor)


def test_docs_service_get_doc_and_not_found() -> None:
    cfg = _make_settings()
    svc = DocsService(settings=cfg)
    doc = svc.get_doc("POL-001")
    assert doc["doc_id"] == "POL-001"
    assert "GlobalProtect" in doc["body"]
    with pytest.raises(NotFoundError):
        svc.get_doc("POL-999")
