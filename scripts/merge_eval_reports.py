"""Merge partial HelpdeskGraph eval JSON reports into a single combined report.

Example:
    python scripts/merge_eval_reports.py \
        results/eval_report_groq_batch1.json \
        results/eval_report_groq_batch2.json \
        --out-prefix eval_report_groq
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = PROJECT_ROOT / "results"
BASELINE_PATH = PROJECT_ROOT / "evals" / "baseline.json"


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


def merge_reports(reports: list[dict[str, Any]]) -> dict[str, Any]:
    """Merge multiple eval report dicts by case ID (later reports override earlier ones)."""
    if not reports:
        raise ValueError("At least one report is required to merge.")

    by_id: dict[str, dict[str, Any]] = {}
    for rep in reports:
        for case in rep.get("cases", []):
            by_id[str(case["id"])] = case

    def _sort_key(cid: str) -> tuple[int, str]:
        if "-" in cid and cid.split("-", 1)[1].isdigit():
            return (int(cid.split("-", 1)[1]), cid)
        return (10**9, cid)

    merged_cases = [by_id[k] for k in sorted(by_id, key=_sort_key)]
    by_category: dict[str, list[bool]] = defaultdict(list)
    for c in merged_cases:
        by_category[str(c["category"])].append(bool(c["passed"]))

    total = len(merged_cases)
    passed_count = sum(1 for c in merged_cases if c["passed"])
    pass_rate = round((passed_count / total) * 100.0, 2) if total else 0.0
    critical_failures = [c["id"] for c in merged_cases if c.get("critical") and not c["passed"]]

    categories = {
        cat: {
            "passed": sum(1 for v in vals if v),
            "total": len(vals),
            "pass_rate": round((sum(1 for v in vals if v) / len(vals)) * 100.0, 2),
        }
        for cat, vals in sorted(by_category.items())
    }

    last = reports[-1]
    return {
        "timestamp": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        "mode": last.get("mode", "record"),
        "provider": last.get("provider", "unknown"),
        "model": last.get("model", "unknown"),
        "merged_from": len(reports),
        "total_cases": total,
        "passed_cases": passed_count,
        "failed_cases": total - passed_count,
        "pass_rate": pass_rate,
        "critical_failures": critical_failures,
        "categories": categories,
        "cases": merged_cases,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Merge partial HelpdeskGraph eval reports.")
    parser.add_argument("reports", nargs="+", type=Path, help="Input JSON report files.")
    parser.add_argument("--out-prefix", type=str, default="eval_report_groq")
    parser.add_argument("--baseline", type=Path, default=BASELINE_PATH)
    parser.add_argument("--no-baseline-fail", action="store_true")
    args = parser.parse_args(argv)

    loaded = [json.loads(p.read_text(encoding="utf-8")) for p in args.reports]
    merged = merge_reports(loaded)

    exit_code = 0
    baseline_msg = "no baseline file found"
    if args.baseline.is_file():
        baseline = json.loads(args.baseline.read_text(encoding="utf-8"))
        base_rate = float(baseline.get("pass_rate", 0.0))
        drop = round(base_rate - merged["pass_rate"], 2)
        if merged["critical_failures"]:
            baseline_msg = f"FAIL — critical cases failed: {merged['critical_failures']}"
            exit_code = 1
        elif drop > 3.0:
            baseline_msg = (
                f"FAIL — pass rate dropped by {drop:.2f} points "
                f"(baseline={base_rate:.2f}%, current={merged['pass_rate']:.2f}%)"
            )
            exit_code = 1
        else:
            baseline_msg = (
                f"PASS — baseline={base_rate:.2f}%, current={merged['pass_rate']:.2f}% "
                f"(delta={-drop:+.2f} pts, 0 critical failures)"
            )

    if args.no_baseline_fail:
        exit_code = 0

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    json_path = RESULTS_DIR / f"{args.out_prefix}.json"
    md_path = RESULTS_DIR / f"{args.out_prefix}.md"
    json_path.write_text(json.dumps(merged, indent=2) + "\n", encoding="utf-8")
    _write_markdown_report(merged, md_path, baseline_msg)
    print(
        f"Merged {len(args.reports)} report(s): {merged['passed_cases']}/{merged['total_cases']} "
        f"({merged['pass_rate']:.2f}%) | Critical failures: {len(merged['critical_failures'])}"
    )
    print(f"Wrote {json_path} and {md_path}")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
