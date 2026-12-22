"""Validate environment configuration and optionally probe live LLM keys.

Prints PASS/FAIL per variable and NEVER prints any secret value.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from dotenv import dotenv_values

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ENV_PATH = PROJECT_ROOT / ".env"

REQUIRED_VARS = [
    "GROQ_API_KEY",
    "GOOGLE_API_KEY",
    "GROQ_MODEL",
    "GEMINI_MODEL",
    "PRIMARY_LLM",
    "TICKETS_API_BASE_URL",
    "TICKETS_API_KEY",
    "OAUTH_CLIENT_ID",
    "OAUTH_CLIENT_SECRET",
    "OAUTH_TOKEN_URL",
    "MCP_AUTH_TOKEN",
    "CHROMA_PATH",
    "EMBEDDING_MODEL",
    "FAILURE_INJECTION",
    "LOG_LEVEL",
]

SECRET_VARS = {
    "GROQ_API_KEY",
    "GOOGLE_API_KEY",
    "TICKETS_API_KEY",
    "OAUTH_CLIENT_SECRET",
    "MCP_AUTH_TOKEN",
}

ALLOWED_VALUES: dict[str, set[str]] = {
    "PRIMARY_LLM": {"groq", "gemini"},
    "FAILURE_INJECTION": {"none", "503", "timeout"},
    "LOG_LEVEL": {"DEBUG", "INFO", "WARNING", "ERROR"},
}


def _get_var(name: str, env_map: dict[str, str | None]) -> str:
    val = os.environ.get(name)
    if val is not None:
        return val.strip()
    return (env_map.get(name) or "").strip()


def _probe_groq(api_key: str, model: str) -> tuple[bool, str]:
    try:
        from langchain_groq import ChatGroq
        from pydantic import SecretStr

        llm = ChatGroq(
            api_key=SecretStr(api_key), model=model, temperature=0, max_tokens=64, timeout=15
        )
        resp = llm.invoke("Reply with the single word OK.")
        text = str(resp.content).strip()[:40]
        return True, f"live probe succeeded (model={model}, reply_len={len(text)})"
    except Exception as exc:
        return False, f"live probe failed ({type(exc).__name__})"


def _probe_gemini(api_key: str, model: str) -> tuple[bool, str]:
    try:
        from langchain_google_genai import ChatGoogleGenerativeAI

        llm = ChatGoogleGenerativeAI(
            google_api_key=api_key, model=model, temperature=0, max_output_tokens=64, timeout=15
        )
        resp = llm.invoke("Reply with the single word OK.")
        content = resp.content
        if isinstance(content, list):
            text = "".join(
                str(item.get("text", item)) if isinstance(item, dict) else str(item)
                for item in content
            ).strip()
        else:
            text = str(content).strip()
        return True, f"live probe succeeded (model={model}, reply_len={len(text[:40])})"
    except Exception as exc:
        return False, f"live probe failed ({type(exc).__name__})"


def main() -> int:
    if not ENV_PATH.exists():
        print("FAIL  .env file missing at", ENV_PATH)
        return 1

    env_map = dotenv_values(ENV_PATH)
    all_ok = True
    offline_only = "--offline" in sys.argv

    print("=== HelpdeskGraph Environment Check ===")
    for name in REQUIRED_VARS:
        val = _get_var(name, env_map)
        if not val:
            if name in {"GROQ_API_KEY", "GOOGLE_API_KEY"}:
                print(f"FAIL  {name:<22} missing (user must fill in .env)")
            else:
                print(f"FAIL  {name:<22} missing")
            all_ok = False
            continue

        if name in ALLOWED_VALUES and val not in ALLOWED_VALUES[name]:
            print(f"FAIL  {name:<22} invalid value (allowed: {sorted(ALLOWED_VALUES[name])})")
            all_ok = False
            continue

        if name in SECRET_VARS:
            print(f"PASS  {name:<22} set (hidden, len={len(val)})")
        else:
            print(f"PASS  {name:<22} set ({val})")

    if offline_only:
        print("\nOffline check complete (live LLM probes skipped).")
        return 0 if all_ok else 1

    groq_key = _get_var("GROQ_API_KEY", env_map)
    groq_model = _get_var("GROQ_MODEL", env_map) or "openai/gpt-oss-20b"
    if groq_key:
        ok, msg = _probe_groq(groq_key, groq_model)
        print(f"{'PASS' if ok else 'FAIL'}  {'GROQ_LIVE_PROBE':<22} {msg}")
        all_ok = all_ok and ok
    else:
        print(f"SKIP  {'GROQ_LIVE_PROBE':<22} GROQ_API_KEY not set")

    google_key = _get_var("GOOGLE_API_KEY", env_map)
    gemini_model = _get_var("GEMINI_MODEL", env_map) or "gemini-3.5-flash-lite"
    if google_key:
        ok, msg = _probe_gemini(google_key, gemini_model)
        print(f"{'PASS' if ok else 'FAIL'}  {'GEMINI_LIVE_PROBE':<22} {msg}")
        all_ok = all_ok and ok
    else:
        print(f"SKIP  {'GEMINI_LIVE_PROBE':<22} GOOGLE_API_KEY not set")

    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
