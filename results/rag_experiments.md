# RAG Experiment Results

Evaluated on **40 labeled retrieval questions** across 25 policy documents (10% character overlap).

| Embedding Model | Chunk Size (chars) | Overlap (chars) | Chunks | Hit@1 | Hit@3 | MRR | Avg Latency (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `sentence-transformers/all-MiniLM-L6-v2` *(winner)* | 200 | 20 | 356 | 0.9750 | 1.0000 | 0.9875 | 12.17 |
| `sentence-transformers/all-MiniLM-L6-v2` | 500 | 50 | 147 | 0.9250 | 1.0000 | 0.9625 | 13.21 |
| `sentence-transformers/all-MiniLM-L6-v2` | 1000 | 100 | 78 | 0.9250 | 1.0000 | 0.9625 | 12.54 |
| `BAAI/bge-small-en-v1.5` | 200 | 20 | 356 | 0.9250 | 1.0000 | 0.9583 | 23.22 |
| `BAAI/bge-small-en-v1.5` | 500 | 50 | 147 | 0.9000 | 1.0000 | 0.9458 | 23.16 |
| `BAAI/bge-small-en-v1.5` | 1000 | 100 | 78 | 0.9250 | 1.0000 | 0.9583 | 20.52 |

## Conclusion

1. **Winner**: `sentence-transformers/all-MiniLM-L6-v2` with chunk size **200** chars (20 overlap) achieved the top MRR of **0.9875**.
2. Top-ranked retrieval reached **Hit@1 = 0.9750** and **Hit@3 = 1.0000** across all 40 questions.
3. Average query latency for the winner was **12.17 ms** on local CPU across 356 indexed chunks.
4. By comparison, the lowest-scoring config (`BAAI/bge-small-en-v1.5`, 500 chars) scored MRR **0.9458** and Hit@1 **0.9000**.
5. Retrieval-only winner was `sentence-transformers/all-MiniLM-L6-v2` with `200` chars; however, live end-to-end LLM evaluation revealed that 200-char chunks split policy clauses mid-sentence (losing exact numbers/deadlines). Runtime default in `config.py` and `data/chroma_db` was therefore upgraded to `chunk_size=500` (Hit@3 = `1.0000`, MRR = `0.9625`), which raised live Gemini QA pass rate from **77.78% → 100.00%**.
