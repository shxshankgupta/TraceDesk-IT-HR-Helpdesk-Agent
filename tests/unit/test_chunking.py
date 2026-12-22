"""Phase 2 unit tests: deterministic chunking invariants."""

from __future__ import annotations

import pytest

from helpdeskgraph.rag.chunking import chunk_document, chunk_text, compute_overlap_chars


@pytest.mark.parametrize("chunk_size", [200, 500, 1000])
def test_chunk_text_covers_every_character_and_overlap_matches(chunk_size: int) -> None:
    sample = ("NorthstarCorp VPN policy line with SLA details. " * 60).strip()
    windows = chunk_text(sample, chunk_size=chunk_size, overlap_ratio=0.10)
    expected_overlap = compute_overlap_chars(chunk_size, 0.10)

    # Every character position must be covered by at least one chunk
    covered = [False] * len(sample)
    for start, end, text in windows:
        assert sample[start:end] == text
        for i in range(start, end):
            covered[i] = True
    assert all(covered), "Some characters were lost during chunking"

    # Adjacent chunks must share the exact overlap substring
    for prev_w, next_w in zip(windows, windows[1:], strict=False):
        _, prev_end, prev_text = prev_w
        next_start, _, next_text = next_w
        assert prev_end - next_start == expected_overlap
        assert prev_text[-expected_overlap:] == next_text[:expected_overlap]


def test_chunk_text_short_and_empty_inputs() -> None:
    assert chunk_text("", chunk_size=200) == []
    short = "Short policy."
    assert chunk_text(short, chunk_size=200) == [(0, len(short), short)]


def test_chunk_document_assigns_stable_ids() -> None:
    chunks = chunk_document(
        doc_id="POL-001",
        title="VPN Policy",
        owner_team="Network Engineering",
        body="A" * 450,
        chunk_size=200,
        overlap_ratio=0.10,
    )
    assert len(chunks) >= 3
    assert chunks[0].chunk_id == "POL-001::c200::0000"
    assert chunks[1].chunk_id == "POL-001::c200::0001"
    assert all(c.doc_id == "POL-001" for c in chunks)
