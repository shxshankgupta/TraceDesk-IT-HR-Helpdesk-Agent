"""Command-line interface for HelpdeskGraph: ``python -m helpdeskgraph.cli "question"``."""

from __future__ import annotations

import argparse
import asyncio
import sys

from helpdeskgraph.clients.mcp_client import HelpdeskMCPClient
from helpdeskgraph.config import configure_logging, load_settings
from helpdeskgraph.graph import run_agent
from helpdeskgraph.llm import HelpdeskLLM, LLMMode, LLMProvider


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="helpdeskgraph",
        description="Ask HelpdeskGraph an IT/HR policy, ticket, or ontology question.",
    )
    parser.add_argument("question", help="Question to ask the agent.")
    parser.add_argument(
        "--llm",
        choices=["groq", "gemini"],
        default=None,
        help="Override PRIMARY_LLM provider.",
    )
    parser.add_argument(
        "--mode",
        choices=["live", "record", "replay"],
        default="live",
        help="LLM execution mode (default: live).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    settings = load_settings(require_llm_keys=False)
    configure_logging(settings.LOG_LEVEL, secrets=settings.secret_values())

    provider: LLMProvider = args.llm or settings.PRIMARY_LLM
    mode: LLMMode = args.mode
    llm = HelpdeskLLM(settings=settings, provider=provider, mode=mode)
    mcp_client = HelpdeskMCPClient(settings=settings)

    state = asyncio.run(run_agent(args.question, llm=llm, mcp_client=mcp_client))

    print("=== Answer ===")
    print(state.get("draft_answer", ""))
    print("\n=== Citations ===")
    citations = state.get("citations") or []
    print(", ".join(citations) if citations else "None")
    print("\n=== Trace ===")
    for step in state.get("trace") or []:
        print(f"  - {step}")
    if state.get("error"):
        print(f"\n=== Error ===\n  {state['error']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
