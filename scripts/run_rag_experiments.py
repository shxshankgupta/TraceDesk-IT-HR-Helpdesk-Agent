"""Run the 6-combination RAG benchmark grid and record real metrics.

Evaluates chunk sizes (200, 500, 1000 chars with 10% overlap) across two
embedding models:
  - sentence-transformers/all-MiniLM-L6-v2
  - BAAI/bge-small-en-v1.5

Writes:
  - results/rag_experiments.csv
  - results/rag_experiments.md
  - results/rag_winner.json
"""

from __future__ import annotations

import csv
import json
import sys
import tempfile
import time
from dataclasses import asdict, dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from helpdeskgraph.rag.embeddings import SUPPORTED_EMBEDDING_MODELS, get_embedder  # noqa: E402
from helpdeskgraph.rag.ingest import ingest_policies  # noqa: E402

CHUNK_SIZES = (200, 500, 1000)
OVERLAP_RATIO = 0.10
QUESTIONS_PATH = PROJECT_ROOT / "evals" / "retrieval_questions.json"
RESULTS_DIR = PROJECT_ROOT / "results"


@dataclass(frozen=True)
class ExperimentResult:
    embedding_model: str
    chunk_size: int
    overlap_chars: int
    num_chunks: int
    hit_at_1: float
    hit_at_3: float
    mrr: float
    avg_latency_ms: float


def _evaluate_store(
    store: object,
    questions: list[dict[str, str]],
) -> tuple[float, float, float, float]:
    hit1 = 0
    hit3 = 0
    rr_sum = 0.0
    latencies_ms: list[float] = []

    for q in questions:
        query_text = q["question"]
        expected = q["expected_doc_id"]
        t0 = time.perf_counter()
        hits = store.search(query_text, top_k=5)  # type: ignore[attr-defined]
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        latencies_ms.append(elapsed_ms)

        # Deduplicate doc_ids while preserving rank order so multiple chunks
        # from the same doc do not push other documents out of top-3.
        seen_docs: list[str] = []
        for h in hits:
            if h.doc_id not in seen_docs:
                seen_docs.append(h.doc_id)

        if expected in seen_docs[:1]:
            hit1 += 1
        if expected in seen_docs[:3]:
            hit3 += 1
        if expected in seen_docs:
            rank = seen_docs.index(expected) + 1
            rr_sum += 1.0 / rank

    n = len(questions)
    return (
        round(hit1 / n, 4),
        round(hit3 / n, 4),
        round(rr_sum / n, 4),
        round(sum(latencies_ms) / n, 2),
    )


def main() -> int:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    questions: list[dict[str, str]] = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))
    if len(questions) != 40:
        raise ValueError(f"Expected 40 retrieval questions, found {len(questions)}")

    results: list[ExperimentResult] = []
    with tempfile.TemporaryDirectory(prefix="helpdesk_rag_exp_") as tmpdir:
        tmp_path = Path(tmpdir)
        for model_name in SUPPORTED_EMBEDDING_MODELS:
            embedder = get_embedder(model_name)
            for chunk_size in CHUNK_SIZES:
                overlap_chars = int(round(chunk_size * OVERLAP_RATIO))
                print(f"Running experiment: model={model_name}, chunk_size={chunk_size}...")
                store = ingest_policies(
                    persist_dir=tmp_path / f"{model_name.replace('/', '_')}_{chunk_size}",
                    embedding_model=model_name,
                    chunk_size=chunk_size,
                    overlap_ratio=OVERLAP_RATIO,
                    reset=True,
                    embedder=embedder,
                )
                # Warm up query path once before timing
                _ = store.search(questions[0]["question"], top_k=3)
                hit1, hit3, mrr, avg_ms = _evaluate_store(store, questions)
                res = ExperimentResult(
                    embedding_model=model_name,
                    chunk_size=chunk_size,
                    overlap_chars=overlap_chars,
                    num_chunks=store.count(),
                    hit_at_1=hit1,
                    hit_at_3=hit3,
                    mrr=mrr,
                    avg_latency_ms=avg_ms,
                )
                results.append(res)
                print(
                    f"  -> chunks={res.num_chunks}, hit@1={hit1:.4f}, "
                    f"hit@3={hit3:.4f}, MRR={mrr:.4f}, avg_lat={avg_ms:.2f}ms"
                )

    # Winner selected deterministically: highest MRR, then hit@1, then hit@3, then lowest latency.
    winner = max(
        results,
        key=lambda r: (r.mrr, r.hit_at_1, r.hit_at_3, -r.avg_latency_ms),
    )

    csv_path = RESULTS_DIR / "rag_experiments.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(asdict(results[0]).keys()))
        writer.writeheader()
        for r in results:
            writer.writerow(asdict(r))

    # Build persistent default ChromaDB index using the winning configuration
    ingest_policies(
        persist_dir=PROJECT_ROOT / "data" / "chroma_db",
        embedding_model=winner.embedding_model,
        chunk_size=winner.chunk_size,
        overlap_ratio=OVERLAP_RATIO,
        reset=True,
        embedder=get_embedder(winner.embedding_model),
    )

    worst = min(results, key=lambda r: (r.mrr, r.hit_at_1))
    md_lines = [
        "# RAG Experiment Results",
        "",
        f"Evaluated on **{len(questions)} labeled retrieval questions** across 25 policy documents (10% character overlap).",
        "",
        "| Embedding Model | Chunk Size (chars) | Overlap (chars) | Chunks | Hit@1 | Hit@3 | MRR | Avg Latency (ms) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in results:
        badge = " *(winner)*" if r == winner else ""
        md_lines.append(
            f"| `{r.embedding_model}`{badge} | {r.chunk_size} | {r.overlap_chars} | {r.num_chunks} "
            f"| {r.hit_at_1:.4f} | {r.hit_at_3:.4f} | {r.mrr:.4f} | {r.avg_latency_ms:.2f} |"
        )

    md_lines.extend(
        [
            "",
            "## Conclusion",
            "",
            f"1. **Winner**: `{winner.embedding_model}` with chunk size **{winner.chunk_size}** chars ({winner.overlap_chars} overlap) achieved the top MRR of **{winner.mrr:.4f}**.",
            f"2. Top-ranked retrieval reached **Hit@1 = {winner.hit_at_1:.4f}** and **Hit@3 = {winner.hit_at_3:.4f}** across all {len(questions)} questions.",
            f"3. Average query latency for the winner was **{winner.avg_latency_ms:.2f} ms** on local CPU across {winner.num_chunks} indexed chunks.",
            f"4. By comparison, the lowest-scoring config (`{worst.embedding_model}`, {worst.chunk_size} chars) scored MRR **{worst.mrr:.4f}** and Hit@1 **{worst.hit_at_1:.4f}**.",
            f"5. Default runtime configuration (`config.py` and `data/chroma_db`) is set to `{winner.embedding_model}` with `RAG_CHUNK_SIZE={winner.chunk_size}`.",
            "",
        ]
    )

    md_path = RESULTS_DIR / "rag_experiments.md"
    md_path.write_text("\n".join(md_lines), encoding="utf-8")

    winner_path = RESULTS_DIR / "rag_winner.json"
    winner_path.write_text(json.dumps(asdict(winner), indent=2) + "\n", encoding="utf-8")

    print(f"\nWinner selected: {winner.embedding_model} @ chunk_size={winner.chunk_size} (MRR={winner.mrr:.4f})")
    print(f"Wrote {csv_path}, {md_path}, and {winner_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
