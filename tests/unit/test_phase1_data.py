"""Phase 1 unit tests: policy documents, ticket seed data, and configuration loading."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from helpdeskgraph.config import PROJECT_ROOT, ConfigError, SecretRedactingFilter, load_settings
from helpdeskgraph.rag.ingest import load_policy_documents


def test_policy_docs_count_unique_ids_and_word_length() -> None:
    docs = load_policy_documents(PROJECT_ROOT / "data" / "docs")
    assert len(docs) == 25
    ids = [d.doc_id for d in docs]
    assert len(set(ids)) == 25
    for doc in docs:
        assert doc.title
        assert doc.owner_team
        raw_words = len(doc.path.read_text(encoding="utf-8").split())
        assert raw_words >= 300, f"{doc.doc_id} has only {raw_words} words"


def test_tickets_seed_schema_and_count() -> None:
    path = PROJECT_ROOT / "data" / "tickets_seed.json"
    tickets = json.loads(path.read_text(encoding="utf-8"))
    assert len(tickets) == 200
    required = {"id", "title", "status", "priority", "type", "team", "assignee", "created_at"}
    seen_ids: set[str] = set()
    for t in tickets:
        assert required.issubset(t.keys())
        assert t["id"] not in seen_ids
        seen_ids.add(t["id"])
        assert t["priority"] in {"P1", "P2", "P3", "P4"}


def test_config_reports_all_missing_variables(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for var in (
        "TICKETS_API_KEY",
        "OAUTH_CLIENT_SECRET",
        "MCP_AUTH_TOKEN",
        "GROQ_API_KEY",
        "GOOGLE_API_KEY",
    ):
        monkeypatch.delenv(var, raising=False)
    empty_env = tmp_path / ".env"
    empty_env.write_text("PRIMARY_LLM=groq\n", encoding="utf-8")

    with pytest.raises(ConfigError) as exc_info:
        load_settings(env_file=empty_env, require_llm_keys=True)
    msg = str(exc_info.value)
    for var in ("TICKETS_API_KEY", "OAUTH_CLIENT_SECRET", "MCP_AUTH_TOKEN", "GROQ_API_KEY", "GOOGLE_API_KEY"):
        assert var in msg


def test_secret_redacting_filter_masks_values() -> None:
    import logging

    redactor = SecretRedactingFilter(secrets=["super-secret-xyz-123"])
    record = logging.LogRecord(
        name="test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="Using key super-secret-xyz-123 and Authorization: Bearer abc.def.ghi",
        args=(),
        exc_info=None,
    )
    assert redactor.filter(record) is True
    assert "super-secret-xyz-123" not in record.msg
    assert "abc.def.ghi" not in record.msg
    assert "[REDACTED]" in record.msg
