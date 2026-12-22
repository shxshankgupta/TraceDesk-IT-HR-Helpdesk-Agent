"""Deterministic character-based text chunking with exact overlap."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TextChunk:
    """A single chunk extracted from a policy document."""

    chunk_id: str
    doc_id: str
    title: str
    owner_team: str
    chunk_index: int
    start_char: int
    end_char: int
    text: str


def compute_overlap_chars(chunk_size: int, overlap_ratio: float = 0.10) -> int:
    """Return the exact integer overlap character count for a chunk size."""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if not 0.0 <= overlap_ratio < 0.5:
        raise ValueError("overlap_ratio must be in [0.0, 0.5)")
    return int(round(chunk_size * overlap_ratio))


def chunk_text(
    text: str,
    chunk_size: int = 500,
    overlap_ratio: float = 0.10,
) -> list[tuple[int, int, str]]:
    """Split ``text`` into overlapping character windows without losing any characters.

    Returns a list of ``(start_char, end_char, chunk_text)`` tuples such that:
    - Every character index ``0..len(text)-1`` is covered by at least one chunk.
    - Adjacent chunks overlap by ``overlap = round(chunk_size * overlap_ratio)`` chars.
    """
    if not text:
        return []
    overlap = compute_overlap_chars(chunk_size, overlap_ratio)
    step = chunk_size - overlap
    if step <= 0:
        raise ValueError("chunk_size must be greater than overlap")

    total_len = len(text)
    if total_len <= chunk_size:
        return [(0, total_len, text)]

    windows: list[tuple[int, int, str]] = []
    start = 0
    while start < total_len:
        end = min(start + chunk_size, total_len)
        windows.append((start, end, text[start:end]))
        if end == total_len:
            break
        start += step
    return windows


def chunk_document(
    doc_id: str,
    title: str,
    owner_team: str,
    body: str,
    chunk_size: int = 500,
    overlap_ratio: float = 0.10,
) -> list[TextChunk]:
    """Chunk a single document into ``TextChunk`` instances with stable IDs."""
    windows = chunk_text(body, chunk_size=chunk_size, overlap_ratio=overlap_ratio)
    chunks: list[TextChunk] = []
    for idx, (start, end, slice_text) in enumerate(windows):
        chunks.append(
            TextChunk(
                chunk_id=f"{doc_id}::c{chunk_size}::{idx:04d}",
                doc_id=doc_id,
                title=title,
                owner_team=owner_team,
                chunk_index=idx,
                start_char=start,
                end_char=end,
                text=slice_text,
            )
        )
    return chunks
