"""FastAPI Tickets REST service backed by SQLite with OAuth2 + X-API-Key auth."""

from __future__ import annotations

import asyncio
import hmac
import json
import logging
import os
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, status
from pydantic import BaseModel, Field

from helpdeskgraph.config import PROJECT_ROOT, Settings, get_settings
from helpdeskgraph.rest.oauth import OAuthTokenStore, build_oauth_router

logger = logging.getLogger(__name__)

SEED_PATH = PROJECT_ROOT / "data" / "tickets_seed.json"
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "tickets.db"

TicketStatus = Literal["open", "in_progress", "pending_approval", "resolved", "closed"]
TicketPriority = Literal["P1", "P2", "P3", "P4"]


class TicketCreate(BaseModel):
    """Payload to create a new helpdesk ticket."""

    title: str = Field(..., min_length=3, max_length=200)
    type: str = Field(..., min_length=2, max_length=60)
    team: str = Field(..., min_length=2, max_length=80)
    priority: TicketPriority = Field(default="P3")
    assignee: str = Field(default="Unassigned", max_length=80)


class TicketUpdate(BaseModel):
    """Partial update payload for an existing ticket."""

    title: str | None = Field(default=None, min_length=3, max_length=200)
    status: TicketStatus | None = Field(default=None)
    priority: TicketPriority | None = Field(default=None)
    team: str | None = Field(default=None, min_length=2, max_length=80)
    assignee: str | None = Field(default=None, min_length=1, max_length=80)


class TicketRecord(BaseModel):
    """Serialized ticket representation returned by the API."""

    id: str
    title: str
    status: str
    priority: str
    type: str
    team: str
    assignee: str
    created_at: str


class TicketRepository:
    """SQLite persistence layer for helpdesk tickets."""

    def __init__(self, db_path: Path | str = DEFAULT_DB_PATH, seed_path: Path = SEED_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._seed_path = seed_path
        self._init_schema()
        self._seed_if_empty()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS tickets (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    status TEXT NOT NULL,
                    priority TEXT NOT NULL,
                    type TEXT NOT NULL,
                    team TEXT NOT NULL,
                    assignee TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def _seed_if_empty(self) -> None:
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM tickets").fetchone()
            if row and int(row["cnt"]) > 0:
                return
            if not self._seed_path.is_file():
                logger.warning("Seed file not found at %s; starting with empty DB", self._seed_path)
                return
            items = json.loads(self._seed_path.read_text(encoding="utf-8"))
            conn.executemany(
                """
                INSERT INTO tickets (id, title, status, priority, type, team, assignee, created_at)
                VALUES (:id, :title, :status, :priority, :type, :team, :assignee, :created_at)
                """,
                items,
            )
            conn.commit()

    def _next_id(self, conn: sqlite3.Connection) -> str:
        rows = conn.execute("SELECT id FROM tickets").fetchall()
        max_num = 1000
        for r in rows:
            raw = str(r["id"])
            if raw.startswith("TKT-") and raw[4:].isdigit():
                max_num = max(max_num, int(raw[4:]))
        return f"TKT-{max_num + 1}"

    def create(self, payload: TicketCreate) -> TicketRecord:
        now = datetime.now(UTC).isoformat().replace("+00:00", "Z")
        with self._connect() as conn:
            ticket_id = self._next_id(conn)
            record = TicketRecord(
                id=ticket_id,
                title=payload.title.strip(),
                status="open",
                priority=payload.priority,
                type=payload.type.strip().upper(),
                team=payload.team.strip(),
                assignee=payload.assignee.strip(),
                created_at=now,
            )
            conn.execute(
                """
                INSERT INTO tickets (id, title, status, priority, type, team, assignee, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.id,
                    record.title,
                    record.status,
                    record.priority,
                    record.type,
                    record.team,
                    record.assignee,
                    record.created_at,
                ),
            )
            conn.commit()
        return record

    def get(self, ticket_id: str) -> TicketRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM tickets WHERE id = ?",
                (ticket_id.strip().upper(),),
            ).fetchone()
        if row is None:
            return None
        return TicketRecord(**dict(row))

    def update(self, ticket_id: str, payload: TicketUpdate) -> TicketRecord | None:
        existing = self.get(ticket_id)
        if existing is None:
            return None
        updates = payload.model_dump(exclude_none=True)
        if not updates:
            return existing
        merged = existing.model_copy(update=updates)
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE tickets
                SET title = ?, status = ?, priority = ?, team = ?, assignee = ?
                WHERE id = ?
                """,
                (
                    merged.title,
                    merged.status,
                    merged.priority,
                    merged.team,
                    merged.assignee,
                    merged.id,
                ),
            )
            conn.commit()
        return merged

    def search(
        self,
        *,
        q: str | None = None,
        status_filter: str | None = None,
        priority: str | None = None,
        team: str | None = None,
        ticket_type: str | None = None,
        limit: int = 20,
    ) -> list[TicketRecord]:
        clauses: list[str] = []
        params: list[object] = []
        if q:
            clauses.append("(LOWER(title) LIKE ? OR LOWER(id) LIKE ?)")
            like = f"%{q.strip().lower()}%"
            params.extend([like, like])
        if status_filter:
            clauses.append("LOWER(status) = ?")
            params.append(status_filter.strip().lower())
        if priority:
            clauses.append("UPPER(priority) = ?")
            params.append(priority.strip().upper())
        if team:
            clauses.append("LOWER(team) LIKE ?")
            params.append(f"%{team.strip().lower()}%")
        if ticket_type:
            clauses.append("UPPER(type) = ?")
            params.append(ticket_type.strip().upper())

        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT * FROM tickets {where} ORDER BY created_at DESC LIMIT ?"
        params.append(max(1, min(limit, 100)))
        with self._connect() as conn:
            rows = conn.execute(sql, tuple(params)).fetchall()
        return [TicketRecord(**dict(r)) for r in rows]


def create_tickets_app(
    *,
    settings: Settings | None = None,
    db_path: Path | str | None = None,
    token_ttl_seconds: int = 300,
    failure_injection: Literal["none", "503", "timeout"] | None = None,
    timeout_delay_seconds: float = 5.0,
) -> FastAPI:
    """Factory creating a configured FastAPI Tickets REST application."""
    cfg = settings or get_settings()
    repo = TicketRepository(db_path=db_path or DEFAULT_DB_PATH)
    token_store = OAuthTokenStore(
        client_id=cfg.OAUTH_CLIENT_ID,
        client_secret=cfg.OAUTH_CLIENT_SECRET.get_secret_value(),
        token_ttl_seconds=token_ttl_seconds,
    )
    expected_api_key = cfg.TICKETS_API_KEY.get_secret_value()

    app = FastAPI(title="HelpdeskGraph Tickets API", version="0.1.0")
    app.state.repo = repo
    app.state.token_store = token_store
    app.state.failure_injection = failure_injection

    async def _maybe_inject_failure(request: Request) -> None:
        if request.url.path in {"/health", "/oauth/token"}:
            return
        mode = (
            app.state.failure_injection
            or os.environ.get("FAILURE_INJECTION")
            or cfg.FAILURE_INJECTION
            or "none"
        ).lower()
        if mode == "503":
            logger.warning("FAILURE_INJECTION active: returning 503 for %s", request.url.path)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Injected transient service outage (503).",
            )
        if mode == "timeout":
            logger.warning("FAILURE_INJECTION active: sleeping %.1fs for %s", timeout_delay_seconds, request.url.path)
            await asyncio.sleep(timeout_delay_seconds)
            raise HTTPException(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                detail="Injected upstream timeout.",
            )

    def _require_auth(
        authorization: str | None = Header(default=None),
        x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    ) -> str:
        # Validate X-API-Key first using constant-time compare
        if not x_api_key or not hmac.compare_digest(
            x_api_key.encode("utf-8"), expected_api_key.encode("utf-8")
        ):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing or invalid X-API-Key header.",
            )
        if not authorization or not authorization.lower().startswith("bearer "):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing or malformed Authorization Bearer token.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        token = authorization.split(" ", 1)[1].strip()
        record = token_store.validate_token(token)
        if record is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Access token expired or invalid.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return record.client_id

    app.include_router(build_oauth_router(token_store))

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post(
        "/tickets",
        response_model=TicketRecord,
        status_code=status.HTTP_201_CREATED,
        dependencies=[Depends(_maybe_inject_failure), Depends(_require_auth)],
    )
    async def create_ticket(payload: TicketCreate) -> TicketRecord:
        return repo.create(payload)

    @app.get(
        "/tickets",
        response_model=list[TicketRecord],
        dependencies=[Depends(_maybe_inject_failure), Depends(_require_auth)],
    )
    async def search_tickets(
        q: str | None = Query(default=None),
        status_filter: str | None = Query(default=None, alias="status"),
        priority: str | None = Query(default=None),
        team: str | None = Query(default=None),
        ticket_type: str | None = Query(default=None, alias="type"),
        limit: int = Query(default=20, ge=1, le=100),
    ) -> list[TicketRecord]:
        return repo.search(
            q=q,
            status_filter=status_filter,
            priority=priority,
            team=team,
            ticket_type=ticket_type,
            limit=limit,
        )

    @app.get(
        "/tickets/{ticket_id}",
        response_model=TicketRecord,
        dependencies=[Depends(_maybe_inject_failure), Depends(_require_auth)],
    )
    async def get_ticket(ticket_id: str) -> TicketRecord:
        rec = repo.get(ticket_id)
        if rec is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Ticket '{ticket_id}' not found.",
            )
        return rec

    @app.patch(
        "/tickets/{ticket_id}",
        response_model=TicketRecord,
        dependencies=[Depends(_maybe_inject_failure), Depends(_require_auth)],
    )
    async def update_ticket(ticket_id: str, payload: TicketUpdate) -> TicketRecord:
        rec = repo.update(ticket_id, payload)
        if rec is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Ticket '{ticket_id}' not found.",
            )
        return rec

    return app


app = create_tickets_app()
