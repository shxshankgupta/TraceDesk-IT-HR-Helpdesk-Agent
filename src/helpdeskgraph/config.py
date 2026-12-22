"""Application configuration and secret-safe loading via pydantic-settings."""

from __future__ import annotations

import logging
import os
import re
from functools import lru_cache
from pathlib import Path
from typing import Literal

from dotenv import dotenv_values
from pydantic import Field, SecretStr, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class ConfigError(RuntimeError):
    """Raised when required environment configuration is missing or invalid."""


class Settings(BaseSettings):
    """Validated runtime settings for HelpdeskGraph.

    Secrets are wrapped in ``SecretStr`` so they are masked in repr/logging.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True,
    )

    # LLM providers
    GROQ_API_KEY: SecretStr | None = Field(default=None)
    GOOGLE_API_KEY: SecretStr | None = Field(default=None)
    GROQ_MODEL: str = Field(default="openai/gpt-oss-20b")
    GEMINI_MODEL: str = Field(default="gemini-3.5-flash-lite")
    PRIMARY_LLM: Literal["groq", "gemini"] = Field(default="groq")

    # Tickets REST API & OAuth2
    TICKETS_API_BASE_URL: str = Field(default="http://127.0.0.1:8000")
    TICKETS_API_KEY: SecretStr
    OAUTH_CLIENT_ID: str = Field(default="helpdesk-mcp-client")
    OAUTH_CLIENT_SECRET: SecretStr
    OAUTH_TOKEN_URL: str = Field(default="http://127.0.0.1:8000/oauth/token")

    # MCP Auth
    MCP_AUTH_TOKEN: SecretStr

    # RAG / Vector store
    CHROMA_PATH: Path = Field(default=Path("data/chroma_db"))
    EMBEDDING_MODEL: str = Field(default="sentence-transformers/all-MiniLM-L6-v2")
    RAG_CHUNK_SIZE: int = Field(default=500, ge=100, le=4000)
    RAG_CHUNK_OVERLAP_RATIO: float = Field(default=0.10, ge=0.0, lt=0.5)

    # Diagnostics & fault injection
    FAILURE_INJECTION: Literal["none", "503", "timeout"] = Field(default="none")
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = Field(default="INFO")

    def secret_values(self) -> list[str]:
        """Return non-empty raw secret strings solely for log redaction."""
        candidates = [
            self.GROQ_API_KEY,
            self.GOOGLE_API_KEY,
            self.TICKETS_API_KEY,
            self.OAUTH_CLIENT_SECRET,
            self.MCP_AUTH_TOKEN,
        ]
        result: list[str] = []
        for item in candidates:
            if item is not None:
                raw = item.get_secret_value().strip()
                if len(raw) >= 4:
                    result.append(raw)
        return result

    def require_llm_key(self, provider: Literal["groq", "gemini"]) -> str:
        """Return the API key for ``provider`` or raise ``ConfigError``."""
        if provider == "groq":
            val = self.GROQ_API_KEY.get_secret_value().strip() if self.GROQ_API_KEY else ""
            if not val:
                raise ConfigError("Missing required environment variable: GROQ_API_KEY")
            return val
        val = self.GOOGLE_API_KEY.get_secret_value().strip() if self.GOOGLE_API_KEY else ""
        if not val:
            raise ConfigError("Missing required environment variable: GOOGLE_API_KEY")
        return val


def _format_validation_error(exc: ValidationError) -> str:
    missing: list[str] = []
    invalid: list[str] = []
    for err in exc.errors():
        loc = ".".join(str(part) for part in err.get("loc", ()))
        if err.get("type") == "missing":
            missing.append(loc)
        else:
            invalid.append(f"{loc} ({err.get('msg', 'invalid value')})")
    parts: list[str] = []
    if missing:
        parts.append(f"Missing required environment variables: {', '.join(missing)}")
    if invalid:
        parts.append(f"Invalid environment variables: {', '.join(invalid)}")
    return " | ".join(parts) if parts else "Invalid environment configuration."


def load_settings(
    env_file: Path | str | None = None,
    *,
    require_llm_keys: bool = False,
) -> Settings:
    """Load and validate settings, raising one clear ``ConfigError`` on failure.

    Args:
        env_file: Optional explicit path to a ``.env`` file.
        require_llm_keys: When True, also require non-empty ``GROQ_API_KEY`` and
            ``GOOGLE_API_KEY`` and include them in the single aggregated error.
    """
    target_env = Path(env_file) if env_file is not None else PROJECT_ROOT / ".env"
    merged_missing: list[str] = []
    env_map = dotenv_values(target_env) if target_env.exists() else {}

    def _effective(name: str) -> str:
        val = os.environ.get(name)
        if val is not None:
            return val.strip()
        return (env_map.get(name) or "").strip()

    for key in ("TICKETS_API_KEY", "OAUTH_CLIENT_SECRET", "MCP_AUTH_TOKEN"):
        if not _effective(key):
            merged_missing.append(key)

    if require_llm_keys:
        for key in ("GROQ_API_KEY", "GOOGLE_API_KEY"):
            if not _effective(key):
                merged_missing.append(key)

    settings_kwargs: dict[str, object] = {}
    if env_file is not None or target_env.exists():
        settings_kwargs["_env_file"] = str(target_env)

    try:
        settings = Settings(**settings_kwargs)  # type: ignore[arg-type]
    except ValidationError as exc:
        msg = _format_validation_error(exc)
        if merged_missing:
            unique = sorted(set(merged_missing))
            raise ConfigError(
                f"Missing required environment variables: {', '.join(unique)}. ({msg})"
            ) from exc
        raise ConfigError(msg) from exc

    if merged_missing:
        unique = sorted(set(merged_missing))
        raise ConfigError(f"Missing required environment variables: {', '.join(unique)}")

    return settings


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings loaded from default ``.env``."""
    return load_settings()


class SecretRedactingFilter(logging.Filter):
    """Logging filter that replaces known secret values and bearer tokens with ``[REDACTED]``."""

    _BEARER_RE = re.compile(r"(?i)(Bearer\s+)[A-Za-z0-9._\-~+/=]+")
    _APIKEY_HEADER_RE = re.compile(r"(?i)(X-API-Key['\"]?\s*[:=]\s*['\"]?)[A-Za-z0-9._\-~+/=]+")

    def __init__(self, secrets: list[str] | None = None) -> None:
        super().__init__()
        self._secrets: list[str] = list(secrets or [])

    def add_secret(self, value: str) -> None:
        """Register an additional runtime secret (e.g., issued OAuth access token)."""
        cleaned = value.strip()
        if len(cleaned) >= 4 and cleaned not in self._secrets:
            self._secrets.append(cleaned)

    def _redact(self, text: str) -> str:
        redacted = text
        for secret in self._secrets:
            if secret in redacted:
                redacted = redacted.replace(secret, "[REDACTED]")
        redacted = self._BEARER_RE.sub(r"\1[REDACTED]", redacted)
        redacted = self._APIKEY_HEADER_RE.sub(r"\1[REDACTED]", redacted)
        return redacted

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = self._redact(record.msg)
        if record.args:
            if isinstance(record.args, dict):
                record.args = {
                    k: self._redact(str(v)) if isinstance(v, str) else v
                    for k, v in record.args.items()
                }
            elif isinstance(record.args, tuple):
                record.args = tuple(
                    self._redact(a) if isinstance(a, str) else a for a in record.args
                )
        return True


def configure_logging(level: str = "INFO", secrets: list[str] | None = None) -> SecretRedactingFilter:
    """Configure root logging with secret redaction and return the active filter."""
    root = logging.getLogger()
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    redactor = SecretRedactingFilter(secrets=secrets)
    if not root.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
        )
        root.addHandler(handler)
    for existing_handler in root.handlers:
        existing_handler.addFilter(redactor)
    return redactor
