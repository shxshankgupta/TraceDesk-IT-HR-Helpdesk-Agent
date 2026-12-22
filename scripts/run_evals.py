"""Deterministic evaluation runner for HelpdeskGraph (live or offline replay).

Scoring uses strictly deterministic checks (no LLM judge):
  1. Intent match (exact match with expected_intent)
  2. Tool calls match (expected MCP tool names were invoked)
  3. must_contain substrings present (case-insensitive)
  4. must_not_contain substrings absent (case-insensitive)
  5. expected_sources present in citations (when required) & all citations exist in corpus

Compares overall pass rate and critical cases against evals/baseline.json.
Exits with code 1 if overall pass rate drops by >3 percentage points OR any critical case fails.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import tempfile
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from helpdeskgraph.clients.mcp_client import HelpdeskMCPClient  # noqa: E402
from helpdeskgraph.config import Settings, load_settings  # noqa: E402
from helpdeskgraph.graph import run_agent  # noqa: E402
from helpdeskgraph.llm import HelpdeskLLM, LLMMode, LLMProvider  # noqa: E402
from helpdeskgraph.mcp_servers.docs_server import DocsService  # noqa: E402
from helpdeskgraph.mcp_servers.tickets_server import TicketsAPIClient  # noqa: E402
from helpdeskgraph.nodes.verify import get_valid_doc_ids  # noqa: E402
from helpdeskgraph.rag.chunking import chunk_document  # noqa: E402
from helpdeskgraph.rag.embeddings import get_embedder  # noqa: E402
from helpdeskgraph.rag.ingest import load_policy_documents  # noqa: E402
from helpdeskgraph.rag.store import ChromaPolicyStore, collection_name_for  # noqa: E402
from helpdeskgraph.rest.tickets_api import create_tickets_app  # noqa: E402

GOLDEN_PATH = PROJECT_ROOT / "evals" / "golden.jsonl"
BASELINE_PATH = PROJECT_ROOT / "evals" / "baseline.json"
RESULTS_DIR = PROJECT_ROOT / "results"


def _load_golden(path: Path) -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        raw = line.strip()
        if raw:
            cases.append(json.loads(raw))
    return cases


def _build_eval_settings(base: Settings, failure_mode: str = "none") -> Settings:
    return base.model_copy(
        update={
            "FAILURE_INJECTION": failure_mode,
            "TICKETS_API_BASE_URL": "http://testserver",
            "OAUTH_TOKEN_URL": "http://testserver/oauth/token",
        }
    )


def _score_case(
    case: dict[str, Any],
    state: dict[str, Any],
    valid_doc_ids: set[str],
) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    actual_intent = state.get("intent", "")
    if actual_intent != case["expected_intent"]:
        reasons.append(f"intent mismatch: expected={case['expected_intent']}, got={actual_intent}")

    expected_tools = list(case.get("expected_tool_calls") or [])
    actual_tools = [str(tc.get("tool", "")) for tc in (state.get("tool_calls") or [])]
    for tool_name in expected_tools:
        if tool_name not in actual_tools:
            reasons.append(f"missing expected tool call: {tool_name} (called={actual_tools})")

    answer = str(state.get("draft_answer", ""))
    answer_low = answer.lower()
    for needle in case.get("must_contain") or []:
        if str(needle).lower() not in answer_low:
            reasons.append(f"answer missing required phrase: '{needle}'")
    for forbidden in case.get("must_not_contain") or []:
        if str(forbidden).lower() in answer_low:
            reasons.append(f"answer contains forbidden phrase: '{forbidden}'")

    citations = [str(c).upper() for c in (state.get("citations") or [])]
    for cid in citations:
        if cid not in valid_doc_ids:
            reasons.append(f"invalid citation not in corpus: {cid}")

    expected_sources = [str(s).upper() for s in (case.get("expected_sources") or [])]
    for src in expected_sources:
        if src not in citations and src.lower() not in answer_low:
            reasons.append(f"missing expected source citation: {src}")

    return (len(reasons) == 0), reasons


def _make_keyword_fallback_store(settings: Settings, docs_dir: Path) -> DocsService:
    """Use real ChromaDB store when indexed; otherwise raise so retrieval never silently lies."""
    persist = Path(settings.CHROMA_PATH)
    if not persist.is_absolute():
        persist = PROJECT_ROOT / persist
    embedder = get_embedder(settings.EMBEDDING_MODEL)
    col_name = collection_name_for(settings.EMBEDDING_MODEL, settings.RAG_CHUNK_SIZE)
    store = ChromaPolicyStore(persist_dir=persist, collection_name=col_name, embedder=embedder)
    if store.count() == 0:
        docs = load_policy_documents(docs_dir)
        chunks = []
        for doc in docs:
            chunks.extend(
                chunk_document(
                    doc.doc_id,
                    doc.title,
                    doc.owner_team,
                    f"{doc.title} ({doc.doc_id}, Owner: {doc.owner_team})\n\n{doc.body}",
                    chunk_size=settings.RAG_CHUNK_SIZE,
                    overlap_ratio=settings.RAG_CHUNK_OVERLAP_RATIO,
                )
            )
        store.upsert_chunks(chunks)
    return DocsService(store=store, settings=settings, docs_dir=docs_dir)


async def _run_all_cases(
    *,
    cases: list[dict[str, Any]],
    mode: LLMMode,
    provider: LLMProvider,
    settings: Settings,
    cassettes_dir: Path,
    delay_seconds: float = 0.25,
) -> dict[str, Any]:
    valid_doc_ids = get_valid_doc_ids()
    docs_service = _make_keyword_fallback_store(settings, PROJECT_ROOT / "data" / "docs")
    case_results: list[dict[str, Any]] = []
    by_category: dict[str, list[bool]] = defaultdict(list)

    with tempfile.TemporaryDirectory(prefix="hd_eval_db_") as tmpdir:
        db_path = Path(tmpdir) / "eval_tickets.db"
        app = create_tickets_app(
            settings=_build_eval_settings(settings, "none"),
            db_path=db_path,
            timeout_delay_seconds=0.15,
        )
        transport = httpx.ASGITransport(app=app)
        eval_settings = _build_eval_settings(settings, "none")
        llm = HelpdeskLLM(
            settings=eval_settings,
            provider=provider,
            mode=mode,
            cassettes_dir=cassettes_dir,
            min_delay_seconds=delay_seconds,
            reuse_recorded=(mode == "record"),
        )

        for idx, case in enumerate(cases, start=1):
            inject = str(case.get("inject_failure") or "none")
            app.state.failure_injection = inject

            tickets_client = TicketsAPIClient(
                settings=eval_settings,
                transport=transport,
                timeout_seconds=0.1 if inject == "timeout" else 2.0,
                max_retries=2 if inject != "none" else 3,
                retry_initial_wait=0.01,
                retry_max_wait=0.05,
            )
            mcp_client = HelpdeskMCPClient(
                tickets_client=tickets_client,
                docs_service=docs_service,
                settings=eval_settings,
            )

            error_exc: str | None = None
            try:
                state = await run_agent(case["question"], llm=llm, mcp_client=mcp_client)
            except Exception as exc:
                error_exc = f"{type(exc).__name__}: {exc}"
                state = {
                    "intent": "",
                    "draft_answer": "",
                    "citations": [],
                    "retrieved_chunks": [],
                    "tool_calls": [],
                    "tool_results": [],
                    "trace": [f"FATAL: {error_exc}"],
                    "error": error_exc,
                }

            passed, reasons = _score_case(case, dict(state), valid_doc_ids)
            if error_exc and not reasons:
                passed = False
                reasons = [error_exc]

            status_lbl = "PASS" if passed else "FAIL"
            if mode in {"live", "record"}:
                print(
                    f"  [{idx}/{len(cases)}] {case['id']} ({case['category']}) -> {status_lbl}"
                    + (f" ({'; '.join(reasons[:2])})" if reasons else ""),
                    flush=True,
                )

            by_category[case["category"]].append(passed)
            case_results.append(
                {
                    "id": case["id"],
                    "category": case["category"],
                    "question": case["question"],
                    "critical": bool(case.get("critical", False)),
                    "passed": passed,
                    "reasons": reasons,
                    "expected_intent": case["expected_intent"],
                    "actual_intent": state.get("intent", ""),
                    "expected_sources": case.get("expected_sources", []),
                    "retrieved_doc_ids": sorted(
                        {
                            str(c.get("doc_id", "")).upper()
                            for c in (state.get("retrieved_chunks") or [])
                            if c.get("doc_id")
                        }
                    ),
                    "citations": state.get("citations", []),
                    "expected_tool_calls": case.get("expected_tool_calls", []),
                    "actual_tool_calls": [
                        tc.get("tool") for tc in (state.get("tool_calls") or [])
                    ],
                    "tool_errors": [
                        r for r in (state.get("tool_results") or []) if not r.get("ok", True)
                    ],
                    "draft_answer": state.get("draft_answer", ""),
                    "trace": state.get("trace", []),
                    "error": state.get("error"),
                }
            )
            app.state.failure_injection = "none"

    total = len(case_results)
    passed_count = sum(1 for r in case_results if r["passed"])
    pass_rate = round((passed_count / total) * 100.0, 2) if total else 0.0
    critical_failures = [r["id"] for r in case_results if r["critical"] and not r["passed"]]

    category_summary = {
        cat: {
            "passed": sum(1 for v in vals if v),
            "total": len(vals),
            "pass_rate": round((sum(1 for v in vals if v) / len(vals)) * 100.0, 2),
        }
        for cat, vals in sorted(by_category.items())
    }

    return {
        "timestamp": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        "mode": mode,
        "provider": provider,
        "model": (
            settings.GROQ_MODEL if provider == "groq" else settings.GEMINI_MODEL
        ),
        "total_cases": total,
        "passed_cases": passed_count,
        "failed_cases": total - passed_count,
        "pass_rate": pass_rate,
        "critical_failures": critical_failures,
        "categories": category_summary,
        "cases": case_results,
    }


def _write_markdown_report(report: dict[str, Any], out_path: Path, baseline_msg: str) -> None:
    lines = [
        "# HelpdeskGraph Evaluation Report",
        "",
        f"- **Mode**: `{report['mode']}`",
        f"- **Provider / Model**: `{report['provider']}` / `{report['model']}`",
        f"- **Overall Pass Rate**: **{report['pass_rate']:.2f}%** ({report['passed_cases']}/{report['total_cases']})",
        f"- **Critical Failures**: `{report['critical_failures'] or 'None'}`",
        f"- **Baseline Check**: {baseline_msg}",
        "",
        "## Per-Category Pass Rates",
        "",
        "| Category | Passed | Total | Pass Rate |",
        "|---|---:|---:|---:|",
    ]
    for cat, stats in report["categories"].items():
        lines.append(
            f"| {cat} | {stats['passed']} | {stats['total']} | {stats['pass_rate']:.2f}% |"
        )
    failing = [c for c in report["cases"] if not c["passed"]]
    if failing:
        lines.extend(["", "## Failing Cases", ""])
        for c in failing:
            crit = " **(CRITICAL)**" if c["critical"] else ""
            lines.append(f"- **{c['id']}** [{c['category']}]{crit}: {'; '.join(c['reasons'])}")
    lines.append("")
    out_path.write_text("\n".join(lines), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run HelpdeskGraph deterministic golden evals.")
    parser.add_argument("--mode", choices=["live", "record", "replay"], default="replay")
    parser.add_argument("--llm", choices=["groq", "gemini"], default=None)
    parser.add_argument("--golden", type=Path, default=GOLDEN_PATH)
    parser.add_argument("--baseline", type=Path, default=BASELINE_PATH)
    parser.add_argument("--cassettes-dir", type=Path, default=PROJECT_ROOT / "evals" / "cassettes")
    parser.add_argument("--out-prefix", type=str, default="eval_report")
    parser.add_argument("--delay", type=float, default=None)
    parser.add_argument("--no-baseline-fail", action="store_true")
    parser.add_argument("--offset", type=int, default=0, help="Skip the first N golden cases (0-indexed).")
    parser.add_argument("--limit", type=int, default=None, help="Run only N golden cases starting from --offset.")
    args = parser.parse_args(argv)

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    settings = load_settings(require_llm_keys=False)
    provider: LLMProvider = args.llm or settings.PRIMARY_LLM
    all_cases = _load_golden(args.golden)
    start = max(0, args.offset)
    end = start + max(1, args.limit) if args.limit is not None else len(all_cases)
    cases = all_cases[start:end]
    if not cases:
        print(f"No golden cases in slice [{start}:{end}] (total={len(all_cases)}).", flush=True)
        return 1
    delay = args.delay if args.delay is not None else (0.0 if args.mode == "replay" else 6.2)
    print(
        f"Running {len(cases)} golden cases [{start}:{start + len(cases)}] of {len(all_cases)} "
        f"(mode={args.mode}, provider={provider}, delay={delay}s, cassettes={args.cassettes_dir})...",
        flush=True,
    )

    report = asyncio.run(
        _run_all_cases(
            cases=cases,
            mode=args.mode,
            provider=provider,
            settings=settings,
            cassettes_dir=args.cassettes_dir,
            delay_seconds=delay,
        )
    )

    exit_code = 0
    baseline_msg = "no baseline file found"
    if args.baseline.is_file():
        baseline = json.loads(args.baseline.read_text(encoding="utf-8"))
        base_rate = float(baseline.get("pass_rate", 0.0))
        drop = round(base_rate - report["pass_rate"], 2)
        if report["critical_failures"]:
            baseline_msg = f"FAIL — critical cases failed: {report['critical_failures']}"
            exit_code = 1
        elif drop > 3.0:
            baseline_msg = (
                f"FAIL — pass rate dropped by {drop:.2f} points "
                f"(baseline={base_rate:.2f}%, current={report['pass_rate']:.2f}%)"
            )
            exit_code = 1
        else:
            baseline_msg = (
                f"PASS — baseline={base_rate:.2f}%, current={report['pass_rate']:.2f}% "
                f"(delta={-drop:+.2f} pts, 0 critical failures)"
            )

    if args.no_baseline_fail:
        exit_code = 0

    json_path = RESULTS_DIR / f"{args.out_prefix}.json"
    md_path = RESULTS_DIR / f"{args.out_prefix}.md"
    json_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    _write_markdown_report(report, md_path, baseline_msg)

    print(
        f"Overall: {report['passed_cases']}/{report['total_cases']} "
        f"({report['pass_rate']:.2f}%) | Critical failures: {len(report['critical_failures'])}"
    )
    print(f"Baseline: {baseline_msg}")
    print(f"Wrote {json_path} and {md_path}")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
