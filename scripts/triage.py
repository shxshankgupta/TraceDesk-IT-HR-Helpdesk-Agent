"""Triage failing evaluation cases and label root cause (TOOL / DATA / AGENT).

Rules applied in strict order:
  1. Tool error present in trace or tool_errors (for non-expected failure) -> TOOL
  2. Expected policy source doc missing from retrieved_doc_ids -> DATA
  3. Otherwise (correct context & healthy tools, wrong intent or answer) -> AGENT

Writes FAILURES.md in the project root (or specified --out path).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REPORT = PROJECT_ROOT / "results" / "eval_report.json"
DEFAULT_OUT = PROJECT_ROOT / "FAILURES.md"


def classify_failure(case: dict[str, Any]) -> tuple[str, str]:
    """Return ``(label, one_line_explanation)`` for a failing eval case."""
    trace_lines = [str(t) for t in (case.get("trace") or [])]
    trace_joined = " ".join(trace_lines).lower()
    tool_errors = list(case.get("tool_errors") or [])
    expected_sources = [str(s).upper() for s in (case.get("expected_sources") or [])]
    retrieved_ids = {str(d).upper() for d in (case.get("retrieved_doc_ids") or [])}
    reasons = [str(r) for r in (case.get("reasons") or [])]

    # 1. TOOL: tool error present in trace or tool_results (excluding expected tool_failure tests)
    if (tool_errors or "error" in trace_joined or "fatal:" in trace_joined) and case.get(
        "category"
    ) != "tool_failure":
        err_summary = (
            tool_errors[0].get("message", "tool error")
            if tool_errors
            else (reasons[0] if reasons else "tool execution error in trace")
        )
        return "TOOL", f"Tool error occurred during execution: {err_summary}"

    # 2. DATA: expected policy source document missing from RAG retrieval
    missing_sources = [src for src in expected_sources if src not in retrieved_ids]
    if missing_sources:
        return (
            "DATA",
            f"Expected policy source(s) {missing_sources} were missing from retrieved chunks ({sorted(retrieved_ids)}).",
        )

    # 3. AGENT: right context and tools, but wrong intent, missing keyword, or bad phrasing
    detail = "; ".join(reasons) if reasons else "Wrong intent or answer despite valid context."
    return "AGENT", f"Context and tools were healthy, but agent output failed checks: {detail}"


def build_failures_markdown(report: dict[str, Any]) -> str:
    failing = [c for c in report.get("cases", []) if not c.get("passed")]
    lines = [
        "# HelpdeskGraph Failure Triage Report",
        "",
        f"- **Source Report**: `{report.get('mode')}` / `{report.get('provider')}` / `{report.get('model')}`",
        f"- **Total Failing Cases**: {len(failing)} / {report.get('total_cases', 0)}",
        "",
    ]
    if not failing:
        lines.append("No failing cases found.")
        lines.append("")
        return "\n".join(lines)

    counts = {"TOOL": 0, "DATA": 0, "AGENT": 0}
    entries: list[str] = []
    for case in failing:
        label, explanation = classify_failure(case)
        counts[label] += 1
        crit_tag = " **[CRITICAL]**" if case.get("critical") else ""
        trace_block = "\n".join(f"  - `{t}`" for t in (case.get("trace") or ["(no trace)"]))
        entries.extend(
            [
                f"## {case['id']} — `{label}`{crit_tag}",
                "",
                f"- **Category**: `{case.get('category')}`",
                f"- **Question**: {case.get('question')}",
                f"- **Diagnosis**: **{label}** — {explanation}",
                f"- **Failure Reasons**: {'; '.join(case.get('reasons') or [])}",
                "- **Trace**:",
                trace_block,
                "",
            ]
        )

    lines.extend(
        [
            "## Summary by Root Cause",
            "",
            "| Cause | Count |",
            "|---|---:|",
            f"| `TOOL` | {counts['TOOL']} |",
            f"| `DATA` | {counts['DATA']} |",
            f"| `AGENT` | {counts['AGENT']} |",
            "",
            *entries,
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Triage eval failures into FAILURES.md.")
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)

    if not args.report.is_file():
        print(f"ERROR: report file not found: {args.report}")
        return 1

    report = json.loads(args.report.read_text(encoding="utf-8"))
    md = build_failures_markdown(report)
    args.out.write_text(md, encoding="utf-8")
    failing_count = sum(1 for c in report.get("cases", []) if not c.get("passed"))
    print(f"Triaged {failing_count} failing case(s) -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
