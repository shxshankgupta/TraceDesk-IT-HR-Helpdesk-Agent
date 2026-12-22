"""Record live LLM cassettes for all golden eval cases into evals/cassettes/.

Requires valid API keys in .env for the chosen provider (--llm groq|gemini).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

import httpx

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from helpdeskgraph.clients.mcp_client import HelpdeskMCPClient  # noqa: E402
from helpdeskgraph.config import load_settings  # noqa: E402
from helpdeskgraph.graph import run_agent  # noqa: E402
from helpdeskgraph.llm import HelpdeskLLM, LLMProvider  # noqa: E402
from helpdeskgraph.mcp_servers.docs_server import DocsService  # noqa: E402
from helpdeskgraph.mcp_servers.tickets_server import TicketsAPIClient  # noqa: E402
from helpdeskgraph.rest.tickets_api import create_tickets_app  # noqa: E402

GOLDEN_PATH = PROJECT_ROOT / "evals" / "golden.jsonl"
CASSETTES_DIR = PROJECT_ROOT / "evals" / "cassettes"


async def _record(
    provider: LLMProvider,
    golden_path: Path,
    cassettes_dir: Path,
    delay_seconds: float,
) -> int:
    settings = load_settings(require_llm_keys=False)
    # Fail fast if chosen provider key is missing
    settings.require_llm_key(provider)
    eval_settings = settings.model_copy(
        update={
            "TICKETS_API_BASE_URL": "http://testserver",
            "OAUTH_TOKEN_URL": "http://testserver/oauth/token",
        }
    )
    docs_service = DocsService(settings=eval_settings)
    llm = HelpdeskLLM(
        settings=eval_settings,
        provider=provider,
        mode="record",
        cassettes_dir=cassettes_dir,
        min_delay_seconds=delay_seconds,
        reuse_recorded=True,
    )
    cases: list[dict[str, Any]] = [
        json.loads(line)
        for line in golden_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    with tempfile.TemporaryDirectory(prefix="hd_rec_db_") as tmpdir:
        app = create_tickets_app(
            settings=eval_settings,
            db_path=Path(tmpdir) / "rec.db",
            timeout_delay_seconds=0.15,
        )
        transport = httpx.ASGITransport(app=app)
        for idx, case in enumerate(cases, start=1):
            inject = str(case.get("inject_failure") or "none")
            app.state.failure_injection = inject
            t_client = TicketsAPIClient(
                settings=eval_settings,
                transport=transport,
                timeout_seconds=0.1 if inject == "timeout" else 2.0,
                max_retries=2 if inject != "none" else 3,
                retry_initial_wait=0.01,
                retry_max_wait=0.05,
            )
            mcp_client = HelpdeskMCPClient(
                tickets_client=t_client,
                docs_service=docs_service,
                settings=eval_settings,
            )
            await run_agent(case["question"], llm=llm, mcp_client=mcp_client)
            print(f"[{idx}/{len(cases)}] recorded {case['id']} ({case['category']})", flush=True)
            app.state.failure_injection = "none"

    print(f"Done recording {len(cases)} cases into {cassettes_dir}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Record live LLM cassettes for replay evals.")
    parser.add_argument("--llm", choices=["groq", "gemini"], default=None)
    parser.add_argument("--golden", type=Path, default=GOLDEN_PATH)
    parser.add_argument("--cassettes-dir", type=Path, default=CASSETTES_DIR)
    parser.add_argument(
        "--delay",
        type=float,
        default=None,
        help="Minimum delay in seconds between live LLM calls (defaults: 6.2s for groq, 0.5s for gemini).",
    )
    args = parser.parse_args(argv)

    settings = load_settings(require_llm_keys=False)
    provider: LLMProvider = args.llm or settings.PRIMARY_LLM
    delay = args.delay if args.delay is not None else (6.2 if provider == "groq" else 0.5)
    return asyncio.run(_record(provider, args.golden, args.cassettes_dir, delay))


if __name__ == "__main__":
    raise SystemExit(main())
