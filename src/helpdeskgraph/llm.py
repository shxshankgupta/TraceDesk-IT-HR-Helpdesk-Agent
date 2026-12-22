"""LLM provider wrapper with Groq/Gemini switching, rate-limit backoff, and cassette record/replay."""

from __future__ import annotations

import hashlib
import json
import logging
import re
import time
from pathlib import Path
from typing import Any, Literal, Protocol, TypeVar

from pydantic import BaseModel

from helpdeskgraph.config import PROJECT_ROOT, Settings, get_settings

logger = logging.getLogger(__name__)

LLMMode = Literal["live", "record", "replay"]
LLMProvider = Literal["groq", "gemini"]
CASSETTES_DIR = PROJECT_ROOT / "evals" / "cassettes"

T = TypeVar("T", bound=BaseModel)


class MissingCassetteError(RuntimeError):
    """Raised in ``replay`` mode when no recorded cassette exists for (model, prompt)."""


class TransientLLMError(RuntimeError):
    """Raised for rate-limit / transient upstream LLM errors eligible for retry."""


class LLMClientProtocol(Protocol):
    """Minimal protocol implemented by ``HelpdeskLLM`` and deterministic test stubs."""

    @property
    def provider(self) -> str:
        ...

    @property
    def model_name(self) -> str:
        ...

    def generate_text(self, system_prompt: str, user_prompt: str, *, step: str = "generate") -> str:
        ...

    def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: type[T],
        *,
        step: str = "structured",
    ) -> T:
        ...


_VOLATILE_TS_RE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z")


def compute_cassette_key(model_name: str, system_prompt: str, user_prompt: str, step: str) -> str:
    """Return a deterministic SHA-256 hex digest keyed by (model, step, prompt).

    Volatile ISO-8601 UTC timestamps (e.g., ``created_at`` of newly created tickets)
    are normalized to ``<TIMESTAMP>`` solely for key hashing so replay remains stable.
    """
    norm_user = _VOLATILE_TS_RE.sub("<TIMESTAMP>", user_prompt.strip())
    payload = json.dumps(
        {
            "model": model_name,
            "step": step,
            "system": system_prompt.strip(),
            "user": norm_user,
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24]


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    """Parse a JSON object from raw model output, stripping optional markdown fences."""
    text = raw_text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1 or end <= start:
            raise ValueError(f"LLM output did not contain valid JSON object: {text[:200]}") from None
        parsed = json.loads(text[start : end + 1])
    if not isinstance(parsed, dict):
        raise ValueError("Expected JSON object from LLM structured output")
    return parsed


def _is_retryable_provider_error(exc: Exception) -> bool:
    name = type(exc).__name__.lower()
    msg = str(exc).lower()
    markers = ("rate", "429", "quota", "timeout", "503", "502", "504", "overloaded", "unavailable")
    return any(m in name or m in msg for m in markers)


def _is_daily_quota_error(exc: Exception) -> bool:
    """Return True when a 429 reflects a daily quota cap (RPD/TPD) that short retries cannot clear."""
    msg = str(exc).lower()
    return any(
        marker in msg
        for marker in ("requests per day", "(rpd)", "tokens per day", "(tpd)", "per day")
    )


def _extract_retry_after_seconds(exc: Exception) -> float | None:
    """Parse provider-supplied retry delay hints (e.g., Groq 'try again in 6s' or Gemini retryDelay)."""
    msg = str(exc)
    match = re.search(r"try again in\s+(\d+(?:\.\d+)?)\s*(ms|s)", msg, re.IGNORECASE)
    if match:
        val = float(match.group(1))
        return (val / 1000.0) if match.group(2).lower() == "ms" else val
    match_g = re.search(r"retryDelay['\"]?\s*:\s*['\"]?(\d+(?:\.\d+)?)s", msg, re.IGNORECASE)
    if match_g:
        return float(match_g.group(1))
    return None


class HelpdeskLLM:
    """Unified Groq / Gemini LLM wrapper with temperature=0 and record/replay cassettes."""

    def __init__(
        self,
        *,
        settings: Settings | None = None,
        provider: LLMProvider | None = None,
        mode: LLMMode = "live",
        cassettes_dir: Path | str = CASSETTES_DIR,
        min_delay_seconds: float = 0.25,
        reuse_recorded: bool = False,
    ) -> None:
        self._cfg = settings or get_settings()
        self.provider: LLMProvider = provider or self._cfg.PRIMARY_LLM
        self.mode: LLMMode = mode
        self.cassettes_dir = Path(cassettes_dir)
        self.model_name = (
            self._cfg.GROQ_MODEL if self.provider == "groq" else self._cfg.GEMINI_MODEL
        )
        self._min_delay_seconds = min_delay_seconds
        self._reuse_recorded = reuse_recorded
        self._last_call_ts = 0.0
        self._chat_model: Any | None = None

    def _get_chat_model(self) -> Any:
        if self._chat_model is not None:
            return self._chat_model
        if self.provider == "groq":
            from langchain_groq import ChatGroq
            from pydantic import SecretStr

            api_key = self._cfg.require_llm_key("groq")
            self._chat_model = ChatGroq(
                api_key=SecretStr(api_key),
                model=self.model_name,
                temperature=0,
                timeout=30,
                max_retries=0,
            )
        else:
            from langchain_google_genai import ChatGoogleGenerativeAI

            api_key = self._cfg.require_llm_key("gemini")
            self._chat_model = ChatGoogleGenerativeAI(
                google_api_key=api_key,
                model=self.model_name,
                temperature=0,
                timeout=30,
                max_retries=0,
            )
        return self._chat_model

    def _cassette_path(self, key: str) -> Path:
        return self.cassettes_dir / f"{key}.json"

    def _load_cassette(self, key: str, step: str) -> str:
        path = self._cassette_path(key)
        if not path.is_file():
            raise MissingCassetteError(
                f"Replay mode missing cassette '{key}.json' for model='{self.model_name}', step='{step}'."
            )
        data = json.loads(path.read_text(encoding="utf-8"))
        return str(data["response"])

    def _save_cassette(
        self,
        key: str,
        step: str,
        system_prompt: str,
        user_prompt: str,
        response: str,
    ) -> None:
        self.cassettes_dir.mkdir(parents=True, exist_ok=True)
        path = self._cassette_path(key)
        payload = {
            "key": key,
            "provider": self.provider,
            "model": self.model_name,
            "step": step,
            "system_prompt": system_prompt.strip(),
            "user_prompt": user_prompt.strip(),
            "response": response,
        }
        path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    def _throttle(self) -> None:
        elapsed = time.monotonic() - self._last_call_ts
        if self._last_call_ts > 0 and elapsed < self._min_delay_seconds:
            time.sleep(self._min_delay_seconds - elapsed)
        self._last_call_ts = time.monotonic()

    def _invoke_live(self, system_prompt: str, user_prompt: str) -> str:
        from langchain_core.messages import HumanMessage, SystemMessage

        model = self._get_chat_model()
        max_attempts = 6
        last_exc: Exception | None = None
        for attempt in range(1, max_attempts + 1):
            self._throttle()
            try:
                resp = model.invoke(
                    [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]
                )
                content = resp.content
                if isinstance(content, list):
                    parts = [
                        str(item.get("text", item)) if isinstance(item, dict) else str(item)
                        for item in content
                    ]
                    return "".join(parts).strip()
                return str(content).strip()
            except Exception as exc:
                if _is_daily_quota_error(exc):
                    raise TransientLLMError(f"{type(exc).__name__} (daily quota exhausted): {exc}") from exc
                if not _is_retryable_provider_error(exc):
                    raise
                last_exc = exc
                if attempt == max_attempts:
                    break
                hint = _extract_retry_after_seconds(exc)
                wait_s = (
                    min(max(hint + 1.0, 1.0), 65.0)
                    if hint is not None
                    else min(1.0 * (2 ** (attempt - 1)), 20.0)
                )
                logger.warning(
                    "Transient LLM error (%s); attempt %d/%d, sleeping %.1fs...",
                    type(exc).__name__,
                    attempt,
                    max_attempts,
                    wait_s,
                )
                time.sleep(wait_s)
        assert last_exc is not None
        raise TransientLLMError(f"{type(last_exc).__name__}: {last_exc}") from last_exc

    def generate_text(self, system_prompt: str, user_prompt: str, *, step: str = "generate") -> str:
        """Generate text using live, record, or replay mode."""
        key = compute_cassette_key(self.model_name, system_prompt, user_prompt, step)
        if self.mode == "replay":
            return self._load_cassette(key, step)
        if self.mode == "record" and self._reuse_recorded and self._cassette_path(key).is_file():
            return self._load_cassette(key, step)
        response = self._invoke_live(system_prompt, user_prompt)
        if self.mode == "record":
            self._save_cassette(key, step, system_prompt, user_prompt, response)
        return response

    def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: type[T],
        *,
        step: str = "structured",
    ) -> T:
        """Generate and validate a Pydantic structured output object via JSON schema."""
        schema_json = json.dumps(schema.model_json_schema(), indent=2)
        strict_system = (
            f"{system_prompt.strip()}\n\n"
            "Respond with ONLY a single valid JSON object matching this JSON Schema. "
            "Do not include markdown code fences or extra prose.\n"
            f"JSON Schema:\n{schema_json}"
        )
        raw = self.generate_text(strict_system, user_prompt, step=step)
        parsed = _extract_json_object(raw)
        return schema.model_validate(parsed)
