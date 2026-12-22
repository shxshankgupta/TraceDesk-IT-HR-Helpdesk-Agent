"""Typed error hierarchy for MCP clients and tool servers."""

from __future__ import annotations


class HelpdeskClientError(Exception):
    """Base error for all HelpdeskGraph tool/API client failures."""

    error_code: str = "CLIENT_ERROR"

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code

    def to_tool_payload(self) -> dict[str, object]:
        """Return a structured, secret-free error dictionary for the agent."""
        return {
            "ok": False,
            "error_type": type(self).__name__,
            "error_code": self.error_code,
            "status_code": self.status_code,
            "message": self.message,
        }


class AuthError(HelpdeskClientError):
    """Authentication or authorization failure (401/403 after refresh)."""

    error_code = "AUTH_ERROR"


class RetryableError(HelpdeskClientError):
    """Transient failure (429, 5xx, timeout, network error) after retries exhausted."""

    error_code = "RETRYABLE_ERROR"


class NotFoundError(HelpdeskClientError):
    """Requested resource does not exist (404)."""

    error_code = "NOT_FOUND"


class ToolError(HelpdeskClientError):
    """Non-retryable client or validation failure (4xx other than 401/404)."""

    error_code = "TOOL_ERROR"
