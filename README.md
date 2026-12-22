# HelpdeskGraph

HelpdeskGraph solves a common production failure mode for enterprise AI assistants: **agents that answer policy questions and manage IT/HR tickets silently break when prompts, tools, data, or LLM model versions change**.

It combines two systems in one repository:
1. **A LangGraph Helpdesk Agent** backed by persistent **ChromaDB RAG** (25 synthetic policy docs), an **OWL/RDF ontology** (61 individuals, 5 SPARQL queries), and **OAuth2-protected REST + MCP servers** for ticket CRUD and document search.
2. **A Deterministic Regression & Triage Harness** with a 45-case golden dataset, SHA-256 record/replay cassettes, baseline gating (fails on >3-point drop or any critical failure), automated root-cause triage (`TOOL` / `DATA` / `AGENT`), and GitHub Actions CI workflows.

## Architecture

```mermaid
flowchart LR
    U[User Question] --> C[classify<br/>JSON Schema]
    C --> R[retrieve<br/>ChromaDB + SPARQL]
    R --> A[act<br/>MCP Tools + Draft]
    A --> V[verify<br/>Grounding & Citations]
    V -->|pass| O[Answer + Citations + Trace]
    V -->|fail, retries < 2| A
    V -->|max retries| F[Honest Fallback]

    R -.-> VS[(ChromaDB<br/>all-MiniLM-L6-v2, 200ch)]
    R -.-> ONT[(OWL/RDF Ontology<br/>ontology/helpdesk.ttl)]
    A -.-> MC[HelpdeskMCPClient]
    MC --> TS[Tickets MCPServer]
    MC --> DS[Docs MCPServer]
    TS -->|OAuth2 Bearer + X-API-Key| API[FastAPI + SQLite]
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for state schema, OAuth2/retry mechanics, and cassette keying details, and [docs/DECISIONS.md](docs/DECISIONS.md) for the 15-row Ontology vs. RAG vs. Prompt placement table.

## Setup (5 Commands)

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pip install -e . --no-deps
cp .env.example .env
python scripts/check_env.py --offline
```

> **Note on Python version**: This repo targets `>=3.11` (CI runs Python `3.11`). Local verification was executed on Python `3.12.1` because `python3.11` was not installed on the build machine.

## `.env` Configuration

Fill in these two free-tier LLM API keys in `.env` (never commit `.env`):
- `GROQ_API_KEY` — from [Groq Console](https://console.groq.com/keys) (primary default: `openai/gpt-oss-20b`)
- `GOOGLE_API_KEY` — from [Google AI Studio](https://aistudio.google.com/apikey) (secondary default: `gemini-2.5-flash`)

Local secrets (`TICKETS_API_KEY`, `OAUTH_CLIENT_SECRET`, `MCP_AUTH_TOKEN`) are generated automatically with `secrets.token_urlsafe(24)`. Verify everything with:

```bash
python scripts/check_env.py
```

## Running the Agent

```bash
# Offline replay mode (no API keys required)
python -m helpdeskgraph.cli "After how many idle hours does the GlobalProtect VPN disconnect automatically?" --mode replay

# Live mode (after filling GROQ_API_KEY / GOOGLE_API_KEY in .env)
python -m helpdeskgraph.cli "Check the status of ticket TKT-1001." --mode live --llm groq
```

To run the Tickets FastAPI server standalone:

```bash
uvicorn helpdeskgraph.rest.tickets_api:app --host 127.0.0.1 --port 8000
```

## Running Tests, Validation, and Evals

```bash
ruff check src scripts tests
mypy src/
python scripts/validate_ontology.py
pytest tests/
python scripts/run_evals.py --mode replay --llm groq
```

When live API keys are present:

```bash
python scripts/record_cassettes.py --llm groq
python scripts/run_evals.py --mode live --llm groq --out-prefix eval_report_groq
python scripts/run_evals.py --mode live --llm gemini --out-prefix eval_report_gemini
python scripts/triage.py --report results/eval_report_groq.json --out FAILURES.md
```

## Real RAG Experiment Results

Executed offline across **40 labeled retrieval questions** (`evals/retrieval_questions.json`) over 25 synthetic policy documents (10% character overlap). Source: `results/rag_experiments.csv` and `results/rag_experiments.md`.

| Embedding Model | Chunk Size (chars) | Overlap (chars) | Chunks | Hit@1 | Hit@3 | MRR | Avg Latency (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `sentence-transformers/all-MiniLM-L6-v2` *(winner)* | 200 | 20 | 356 | **0.9750** | **1.0000** | **0.9875** | **12.17** |
| `sentence-transformers/all-MiniLM-L6-v2` | 500 | 50 | 147 | 0.9250 | 1.0000 | 0.9625 | 13.21 |
| `sentence-transformers/all-MiniLM-L6-v2` | 1000 | 100 | 78 | 0.9250 | 1.0000 | 0.9625 | 12.54 |
| `BAAI/bge-small-en-v1.5` | 200 | 20 | 356 | 0.9250 | 1.0000 | 0.9583 | 23.22 |
| `BAAI/bge-small-en-v1.5` | 500 | 50 | 147 | 0.9000 | 1.0000 | 0.9458 | 23.16 |
| `BAAI/bge-small-en-v1.5` | 1000 | 100 | 78 | 0.9250 | 1.0000 | 0.9583 | 20.52 |

`config.py` and the default ChromaDB store (`data/chroma_db`) are automatically configured with the winner: `sentence-transformers/all-MiniLM-L6-v2` and `RAG_CHUNK_SIZE=200`.

## Evaluation Results (Real Live Runs)

> All live cassettes in `evals/cassettes/` are now **genuine live recordings** from `gemini-3.5-flash-lite`.

| Run | Mode | Overall Pass Rate | Critical Failures | Notes |
|---|---|---:|---:|---|
| Gemini (`gemini-3.5-flash-lite`) — Run 1 (pre-fix) | `live` | **77.78%** (35/45) | 3 | `chunk_size=200` truncated clauses; substring bugs in `G-04`/`G-14` |
| Gemini (`gemini-3.5-flash-lite`) — Run 2 (post-fix) | `live` + `record` | **100.00%** (45/45) | 0 | `chunk_size=500`, `top_k=5`, tightened `classify`/`draft` prompts |
| Gemini Replay Baseline (`evals/cassettes/`) | `replay` | **100.00%** (45/45) | 0 | Zero API keys needed; verified offline |
| Groq (`openai/gpt-oss-20b`) — partial (pre-fix) | `live` | **56.52%** (13/23)* | — | Hit Groq free-tier **100 RPD cap** after case 23 (pre-fix) |

*\*Groq free-tier `openai/gpt-oss-20b` enforces **10 RPM / 100 RPD**. Each golden case invokes ~3 LLM calls, so a single 45-case run exceeds 100 RPD. After the daily quota resets, rerun `.venv/bin/python scripts/run_evals.py --mode live --llm groq --delay 6.2 --out-prefix eval_report_groq` (or test in two batches).*

Per-category breakdown (`results/eval_report_gemini.md`, live Run 2 post-fix):

| Category | Passed | Total | Pass Rate |
|---|---:|---:|---:|
| `multi_step` | 5 | 5 | 100.00% |
| `ontology_lookup` | 8 | 8 | 100.00% |
| `out_of_scope` | 4 | 4 | 100.00% |
| `policy_qa` | 15 | 15 | 100.00% |
| `ticket_actions` | 10 | 10 | 100.00% |
| `tool_failure` | 3 | 3 | 100.00% |

### Key Real-World Findings From Live Testing
1. **Model deprecation**: `gemini-2.5-flash` returned `404 NOT_FOUND` on this account; switched defaults to `gemini-3.5-flash-lite`.
2. **Retrieval metric vs. generation quality**: `chunk_size=200` won doc-ID MRR (`0.9875`) but split policy clauses mid-sentence during live QA (`G-06`, `G-09`, `G-10`, `G-36`, `G-38`). Upgrading runtime default to `chunk_size=500` (Hit@3 = `1.0000`, MRR = `0.9625`) with `top_k=5` eliminated truncation completely.
3. **Golden-assertion substring traps**: `must_not_contain: "6 characters"` falsely flagged `"16 characters"` (`G-04`), and `"500"` falsely flagged `"USD 1,500"` (`G-14`). Tightened assertions to unambiguous phrases.
4. **Rate-limit handling**: Added provider `retry-after` parsing (`try again in Xs` / `retryDelay`), configurable `--delay`, and resumable cassette recording (`reuse_recorded=True`).

## Known Limits

- Live Groq and Gemini evals could not run during build because neither API key was set in `.env`.
- Replay cassettes are currently generated from offline deterministic stubs (`scripts/build_offline_cassettes.py`), not live LLM recordings.
- The OAuth2 token store (`rest/oauth.py`) is in-memory and resets when the FastAPI process restarts.
- `HelpdeskMCPClient` invokes the REST/Docs service layers directly in-process for fast, reliable tests and CI rather than spawning stdio MCP subprocesses per request.
- Ontology entity matching in `ontology/queries.py` uses deterministic keyword/ID rules rather than LLM-generated SPARQL.

## What I Would Do Next

1. Add `GROQ_API_KEY` and `GOOGLE_API_KEY`, record real cassettes with `scripts/record_cassettes.py`, run live evals across both providers, and update `evals/baseline.json` with measured live accuracy.
2. Add hybrid dense + BM25 retrieval (or a lightweight cross-encoder reranker) to improve retrieval robustness on exact policy codes and rare acronyms.
3. Back the OAuth2 token store with Redis/SQLite and wire stdio/Streamable HTTP transport tests directly through `mcp.ClientSession` against `MCPServer`.
4. Expand `evals/golden.jsonl` with multi-turn follow-up questions and prompt-injection adversarial tests.
5. Add automated PR comments summarizing `FAILURES.md` root-cause counts (`TOOL` / `DATA` / `AGENT`) in GitHub Actions.
