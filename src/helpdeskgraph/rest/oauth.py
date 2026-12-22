"""Minimal OAuth2 client-credentials token issuer and validator.

Issues short-lived opaque tokens backed by an in-memory store with TTL so
tokens can be validated, expired, and rotated without extra crypto dependencies.
"""

from __future__ import annotations

import hmac
import secrets
import time
from dataclasses import dataclass

from fastapi import APIRouter, Form, HTTPException, status
from pydantic import BaseModel


@dataclass(frozen=True)
class IssuedToken:
    """Metadata stored server-side for an issued access token."""

    client_id: str
    expires_at: float
    scope: str = "tickets:read tickets:write"


class TokenResponse(BaseModel):
    """RFC 6749 OAuth2 access token response payload."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int
    scope: str


class OAuthTokenStore:
    """In-memory OAuth2 client-credentials registry and token store."""

    def __init__(
        self,
        *,
        client_id: str,
        client_secret: str,
        token_ttl_seconds: int = 300,
    ) -> None:
        self._client_id = client_id
        self._client_secret = client_secret
        self._token_ttl_seconds = token_ttl_seconds
        self._tokens: dict[str, IssuedToken] = {}

    def verify_client(self, client_id: str, client_secret: str) -> bool:
        """Constant-time verification of OAuth2 client credentials."""
        id_ok = hmac.compare_digest(client_id.encode("utf-8"), self._client_id.encode("utf-8"))
        secret_ok = hmac.compare_digest(
            client_secret.encode("utf-8"), self._client_secret.encode("utf-8")
        )
        return id_ok and secret_ok

    def issue_token(self, client_id: str) -> TokenResponse:
        """Mint and store a new short-lived opaque bearer token."""
        token = secrets.token_urlsafe(32)
        expires_at = time.time() + self._token_ttl_seconds
        scope = "tickets:read tickets:write"
        self._tokens[token] = IssuedToken(client_id=client_id, expires_at=expires_at, scope=scope)
        return TokenResponse(
            access_token=token,
            token_type="bearer",
            expires_in=self._token_ttl_seconds,
            scope=scope,
        )

    def validate_token(self, token: str) -> IssuedToken | None:
        """Return token metadata if valid and unexpired, else ``None``."""
        record = self._tokens.get(token)
        if record is None:
            return None
        if time.time() >= record.expires_at:
            self._tokens.pop(token, None)
            return None
        return record

    def revoke_all(self) -> None:
        """Invalidate all currently issued tokens (useful for testing 401 refresh)."""
        self._tokens.clear()


def build_oauth_router(store: OAuthTokenStore) -> APIRouter:
    """Create the ``/oauth/token`` FastAPI router bound to ``store``."""
    router = APIRouter(tags=["oauth"])

    @router.post("/oauth/token", response_model=TokenResponse)
    async def issue_access_token(
        grant_type: str = Form(...),
        client_id: str = Form(...),
        client_secret: str = Form(...),
    ) -> TokenResponse:
        if grant_type != "client_credentials":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Unsupported grant_type; expected client_credentials.",
            )
        if not store.verify_client(client_id, client_secret):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid client credentials.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return store.issue_token(client_id)

    return router
