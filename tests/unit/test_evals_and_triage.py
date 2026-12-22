"""Phase 6 unit tests: eval scoring, baseline gating, and failure triage rules."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from merge_eval_reports import merge_reports  # noqa: E402
from triage import classify_failure  # noqa: E402


def test_triage_labels_tool_error() -> None:
    label, reason = classify_failure(
        {
            "category": "ticket_actions",
            "tool_errors": [{"message": "HTTP 503 from tickets API"}],
            "expected_sources": [],
            "retrieved_doc_ids": [],
            "reasons": ["missing expected keyword"],
            "trace": ["act: call get_ticket ok=False"],
        }
    )
    assert label == "TOOL"
    assert "503" in reason


def test_triage_labels_data_when_source_missing_from_retrieval() -> None:
    label, reason = classify_failure(
        {
            "category": "policy_qa",
            "tool_errors": [],
            "expected_sources": ["POL-006"],
            "retrieved_doc_ids": ["POL-001", "POL-002"],
            "reasons": ["missing expected source citation: POL-006"],
            "trace": ["retrieve: rag_chunks=2 docs=['POL-001', 'POL-002']"],
        }
    )
    assert label == "DATA"
    assert "POL-006" in reason


def test_triage_labels_agent_when_context_and_tools_ok() -> None:
    label, reason = classify_failure(
        {
            "category": "policy_qa",
            "tool_errors": [],
            "expected_sources": ["POL-001"],
            "retrieved_doc_ids": ["POL-001"],
            "reasons": ["answer missing required phrase: '4 hours'"],
            "trace": ["retrieve: rag_chunks=1 docs=['POL-001']", "verify: passed=True"],
        }
    )
    assert label == "AGENT"
    assert "4 hours" in reason


def test_merge_reports_deduplicates_and_recomputes_stats() -> None:
    rep1 = {
        "mode": "record",
        "provider": "groq",
        "model": "openai/gpt-oss-20b",
        "cases": [
            {"id": "G-01", "category": "policy_qa", "passed": False, "critical": True, "reasons": ["old"]},
            {"id": "G-02", "category": "policy_qa", "passed": True, "critical": False, "reasons": []},
        ],
    }
    rep2 = {
        "mode": "record",
        "provider": "groq",
        "model": "openai/gpt-oss-20b",
        "cases": [
            {"id": "G-01", "category": "policy_qa", "passed": True, "critical": True, "reasons": []},
            {"id": "G-16", "category": "ticket_actions", "passed": False, "critical": True, "reasons": ["err"]},
        ],
    }
    merged = merge_reports([rep1, rep2])
    assert merged["total_cases"] == 3
    assert merged["passed_cases"] == 2
    assert merged["pass_rate"] == 66.67
    assert merged["critical_failures"] == ["G-16"]
    assert merged["categories"]["policy_qa"]["pass_rate"] == 100.0
    assert merged["categories"]["ticket_actions"]["pass_rate"] == 0.0
