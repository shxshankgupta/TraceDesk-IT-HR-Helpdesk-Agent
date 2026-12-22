# Resume Bullets & Interview Prep — TraceDesk (repo: `HelpdeskGraph`)

> **Naming note:** The repository, Python package, and README are currently named **`HelpdeskGraph`**. Zero references to `TraceDesk` exist in the codebase. Before applying, either rename the repo/README to `TraceDesk` or switch the title below to `HelpdeskGraph` so resume claims match your GitHub link.

> **Do not change code rule:** Only read-only checks were run to verify numbers, and this file (`docs/RESUME_BULLETS.md`) is the only file written.

---

## Verified Numbers

| Metric | Value | Source (file or command) | Verified now (yes/no) |
|---|---|---|---|
| Pytest suite | `27 passed` (in 2.04s) | `.venv/bin/pytest tests/` | yes |
| Ruff lint | `All checks passed!` | `.venv/bin/ruff check src scripts tests` | yes |
| Mypy strict check (`src/`) | `Success: no issues found in 28 source files` | `.venv/bin/mypy src/` | yes |
| Ontology triples | `330` triples | `.venv/bin/python scripts/validate_ontology.py` | yes |
| Ontology individuals | `61` typed individuals (0 errors) | `.venv/bin/python scripts/validate_ontology.py` | yes |
| SPARQL queries passing | `5 / 5` (`12, 4, 16, 16, 25` rows) | `ontology/queries/*.rq` + `validate_ontology.py` | yes |
| RAG experiment configs | `6` (2 embedding models × 3 chunk sizes, 10% overlap) | `results/rag_experiments.csv` | yes |
| RAG retrieval test set | `40` labeled questions | `evals/retrieval_questions.json` | yes |
| RAG best doc-ID config | `all-MiniLM-L6-v2`, `200` chars (`20` overlap), `356` chunks: Hit@1 `0.975`, Hit@3 `1.0`, MRR `0.9875`, latency `12.17 ms` | `results/rag_experiments.csv`, `results/rag_winner.json` | yes |
| RAG active runtime config | `all-MiniLM-L6-v2`, `500` chars (`50` overlap), `147` chunks: Hit@1 `0.925`, Hit@3 `1.0`, MRR `0.9625`, latency `13.21 ms` | `src/helpdeskgraph/config.py`, `results/rag_experiments.csv` | yes |
| Policy documents | `25` markdown docs (`307–434` words each) | `data/docs/*.md` | yes |
| Seed tickets | `200` synthetic tickets | `data/tickets_seed.json` | yes |
| Knowledge placement table | `15` rows | `docs/DECISIONS.md` | yes |
| Golden dataset cases | `45` total (`18` critical): `policy_qa=15`, `ticket_actions=10`, `ontology_lookup=8`, `multi_step=5`, `out_of_scope=4`, `tool_failure=3` | `evals/golden.jsonl` | yes |
| Recorded cassettes | `128` JSON files (all `gemini-3.5-flash-lite`, `live` recordings) | `evals/cassettes/*.json` | yes |
| MCP tool wrappers | `6` total (`create_ticket`, `get_ticket`, `update_ticket`, `search_tickets`, `search_docs`, `get_doc`) | `src/helpdeskgraph/mcp_servers/{tickets,docs}_server.py` | yes |
| REST API endpoints | `6` total (`POST /oauth/token`, `GET /health`, `POST /tickets`, `GET /tickets`, `GET /tickets/{ticket_id}`, `PATCH /tickets/{ticket_id}`) | `src/helpdeskgraph/rest/{oauth,tickets_api}.py` | yes |
| Latest replay eval | `45/45` (`100.00%`), `0` critical failures, baseline `PASS` (`gemini` / `gemini-3.5-flash-lite`) | `HF_HUB_OFFLINE=1 .venv/bin/python scripts/run_evals.py --mode replay --llm gemini` | yes |
| Latest saved Gemini live/record report | `45/45` (`100.00%`), `0` critical failures (`mode: record`, `model: gemini-3.5-flash-lite`) | `results/eval_report_gemini.md` / `.json` | yes |
| Pre-fix Gemini live run (`35/45`, `77.78%`, 3 critical failures) | `35/45` (`77.78%`), critical failures: `G-04`, `G-06`, `G-09` | Prior build task stdout log (`task-255.log`) — **no saved file in `results/`** | no (log only, not saved in `results/` or git) |
| Saved Groq live report | None (`results/eval_report_groq.*` does not exist) | `ls results/` | no (not saved) |
| Partial Groq pre-fix live run (`openai/gpt-oss-20b`) | `13/23` (`56.52%`) before hitting 100 RPD free-tier cap | Prior build task stdout log (`task-254.log`) — **no saved file in `results/`** | no (log only, not saved in `results/` or git) |
| Git history | Not initialized (no `.git` directory / `git` unavailable in sandbox) | `git status` | no |

> Because the pre-fix `77.78%` → `100.00%` before/after comparison is **not** backed by a saved report file in `results/` (Run 2 overwrote `eval_report_gemini.{json,md}`), it is **excluded from the resume bullets below** and explained transparently in Interview Prep.

---

## A) Main Resume Version (4 Bullets)

**TraceDesk — IT/HR Helpdesk Agent & Regression Eval Harness** *(rename repo from `HelpdeskGraph` or use `HelpdeskGraph`)*
*Tech Stack:* Python, LangGraph, FastMCP (MCP SDK), FastAPI, OAuth2, ChromaDB, Sentence-Transformers, RDFLib (OWL/RDF, SPARQL), Pydantic, Tenacity, Pytest, Ruff, Mypy, GitHub Actions

- Built a LangGraph IT/HR helpdesk agent with 6 MCP tool wrappers over an OAuth2-protected FastAPI API (6 endpoints), adding retry and failure handling that passed 27 pytest tests.
- Benchmarked 6 RAG configs in ChromaDB across 2 embedding models and 3 chunk sizes on a 40-question test set, reaching 1.00 Hit@3 and 0.9625 MRR with 500-character chunks.
- Modeled an OWL/RDF helpdesk ontology (61 individuals, 5 SPARQL queries) for team, SLA, and escalation lookups, documenting 15 fact-placement decisions across ontology, RAG, and prompt.
- Created a 45-case golden dataset (18 critical) and GitHub Actions CI with offline replay evals across 128 recorded Gemini responses, scoring 45/45 with ruff and mypy clean.

---

## B) Shorter Version (3 Bullets, Tight One-Page Resume)

**TraceDesk — IT/HR Helpdesk Agent & Eval Harness**
*Python, LangGraph, MCP, OAuth2/FastAPI, ChromaDB, OWL/RDF & SPARQL, Pytest, GitHub Actions*

- Built a LangGraph helpdesk agent with 6 MCP tool wrappers over an OAuth2 FastAPI API (6 endpoints), adding retry and failure handling verified by 27 pytest tests.
- Benchmarked 6 RAG configs in ChromaDB on a 40-question test set (1.00 Hit@3, 0.9625 MRR at 500-char chunks) alongside an OWL/RDF ontology (61 individuals, 5 SPARQL queries).
- Added a 45-case golden dataset (18 critical) and GitHub Actions CI with offline replay evals on 128 recorded Gemini responses, passing 45/45 with ruff and mypy clean.

---

## C) LinkedIn Projects Summary (2 Lines)

Built an IT/HR helpdesk agent in Python using LangGraph, 6 MCP tool wrappers over an OAuth2 FastAPI API, ChromaDB RAG (benchmarked across 6 configs on a 40-question test set), and an OWL/RDF + SPARQL ontology (61 individuals, 5 queries).
Added a 45-case golden dataset, deterministic replay evaluation (45/45 on 128 recorded Gemini responses), failure triage (`TOOL`/`DATA`/`AGENT`), 27 pytest tests, and GitHub Actions CI.

---

## D) GitHub Repo Description (1 Line)

LangGraph IT/HR helpdesk agent with MCP tools, OAuth2 FastAPI backend, ChromaDB RAG experiments, OWL/RDF ontology, and CI replay evaluations.

---

## Step 3: Interview Preparation (10 Likely Questions)

### 1. Why did you pick 500-character chunks when 200-character chunks scored higher MRR?
In `results/rag_experiments.csv`, `sentence-transformers/all-MiniLM-L6-v2` with 200-character chunks (20-char overlap, 356 chunks) achieved the highest **document-level** retrieval score: Hit@1 `0.975`, Hit@3 `1.0`, MRR `0.9875`, latency `12.17 ms`. However, during live end-to-end LLM testing, 200-character windows frequently cut sentences mid-clause—separating a rule from its exact number (like `"60 consecutive calendar days"` or `"USD 25"`). Moving the runtime default in `src/helpdeskgraph/config.py` to 500-character chunks (50-char overlap, 147 chunks) kept Hit@3 at `1.0` with MRR `0.9625` (`13.21 ms` latency) while keeping full policy clauses intact for the LLM.

### 2. How does the `verify` node work, and what happens when it fails?
`src/helpdeskgraph/nodes/verify.py` combines structured LLM verification with hard deterministic checks:
1. It checks that every cited `POL-XXX` ID exists in the real `data/docs/` corpus (stripping/rejecting fabricated IDs).
2. It runs a structured JSON check (`VerificationResult`) verifying `supported_by_context`, `citations_valid`, and `tool_failures_disclosed`.
3. If any tool result had `ok=False`, it enforces a deterministic keyword check (`"fail"`, `"error"`, `"unable"`, `"timeout"`, `"503"`, `"not found"`, etc.) so the model cannot hide a tool failure.
If verification fails, it loops back to `act` with feedback up to `max_retries=2` (without re-running MCP mutating tool calls, avoiding duplicate tickets). If it still fails on the final try, it returns an honest fallback: `"I could not confirm this..."` (listing the real tool error if a tool failed). Out-of-scope refusals short-circuit verification when there are no invalid citations.

### 3. How does the MCP wrapper handle a `401` and a `503`?
In `src/helpdeskgraph/mcp_servers/tickets_server.py`, `TicketsAPIClient.request()` wraps calls in a `tenacity` retry decorator (`stop_after_attempt(3)`, exponential backoff with jitter):
- **`401` (expired/invalid bearer token):** It refreshes the OAuth2 client-credentials token from `/oauth/token` **once** and immediately retries the request. If the second attempt still returns `401`, it raises typed `AuthError` (never loops forever).
- **`503` (and `429`, `500`, `502`, `504`, timeouts, network errors):** It raises `RetryableError` (attaching any JSON `detail` from the server) so `tenacity` retries up to 3 attempts total. If retries are exhausted, `HelpdeskMCPClient` catches `RetryableError` and returns a structured `{ok: false, error_type, error_code, status_code, message}` payload so the agent discloses the real outage.
- **`404` and other `4xx`:** Never retried—mapped directly to `NotFoundError` or `ToolError`.

### 4. Why use an ontology (OWL/RDF + SPARQL) instead of only RAG?
Following `docs/DECISIONS.md` (15 rows), I split facts by stability and structure:
- **Ontology (`ontology/helpdesk.ttl`):** Stable, structured relations that require exact answers with zero hallucination—for example, `GlobalProtect VPN` is owned by `Network Engineering` and escalates to `SRE`, SLA hours (`P1=1h, P2=4h, P3=24h, P4=48h`), `SECURITY_INCIDENT` escalating from `Information Security` to `Legal & Compliance`, which ticket types each team handles, and which roles a policy applies to.
- **RAG (`data/docs/*.md`):** Long, nuanced, or frequently revised prose—VPN MFA exceptions, laptop tiers, meal caps, leave carryover rules, canary rollout steps.
- **Prompt:** Short, fixed behavior invariants—never hide tool failures, refuse out-of-scope queries, cite verified `POL-XXX` IDs, output valid JSON, never leak secrets.

### 5. What does a "critical" test case mean?
In `evals/golden.jsonl`, **18 of 45** cases have `"critical": true`—covering high-risk behaviors like security policy facts (`G-01`, `G-02`, `G-04`, `G-06`, `G-09`, `G-13`, `G-15`), ticket lookups/creation (`G-16`, `G-20`, `G-22`), core ontology lookups (`G-26`, `G-27`, `G-29`), multi-step loss reporting (`G-34`), out-of-scope refusal (`G-39`), and all 3 tool-failure cases (`G-43`, `G-44`, `G-45`). In `scripts/run_evals.py`, **any single critical failure exits with code `1`**, even if the overall pass rate stays within 3 percentage points of `evals/baseline.json`. Non-critical cases only trigger failure if the overall pass rate drops by more than `3.0` points.

### 6. How did the pass rate improve from the earlier run to `45/45`? Which fixes were code, prompt, or golden dataset?
*Caveat first:* The pre-fix `35/45` (`77.78%`) Gemini run is only recorded in the prior build task log (`task-255.log`), **not** as a saved report file in `results/` (Run 2 overwrote `results/eval_report_gemini.{json,md}`), so I do not put `77.78% → 100%` on my resume. Honestly, the 10 failures broke down into three categories:
- **Code / retrieval fixes (`G-06`, `G-10`, `G-36`, `G-38`, and helping `G-09`):** Switched default `RAG_CHUNK_SIZE` from `200` to `500` chars so clauses were not cut in half, and raised `retrieve_node` `rag_k` to `5` for both `policy_question` and `ontology_lookup`.
- **Prompt fixes (`G-09`, `G-35`, `G-37`, and Groq `G-17`):** Tightened `CLASSIFY_SYSTEM_PROMPT` so specific `TKT-XXXX` lookups go to `ticket_status`, mixed policy+owner and SEV-1 policy SLAs go to `policy_question`, and tightened `DRAFT_SYSTEM_PROMPT` to preserve exact numbers/acknowledgment SLAs.
- **Golden dataset bug fixes (`G-03`, `G-04`, `G-14`, `G-28`):** Fixed brittle substring assertions—`G-04` forbade `"6 characters"` which falsely matched `"16 characters"`; `G-14` forbade `"500"` which falsely matched `"USD 1,500"`; `G-03` required hyphenated `"36-month"` instead of `"36"`; `G-28` required `"4.0"` instead of `"4"`.

### 7. How do you keep offline CI replay deterministic when creating tickets generates new timestamps?
In `src/helpdeskgraph/llm.py`, `compute_cassette_key()` hashes `(model, step, system_prompt, user_prompt)` with SHA-256 (truncated to 24 hex chars) to look up files in `evals/cassettes/`. During testing, `create_ticket` produced a fresh `created_at` UTC timestamp every run, causing `MissingCassetteError` on replay. Normalizing ISO-8601 UTC timestamps to `<TIMESTAMP>` inside the hash function only (leaving live prompts untouched) fixed replay determinism. In `replay` mode, a missing cassette always raises `MissingCassetteError` rather than silently calling a live API.

### 8. How does your failure triage script decide between `TOOL`, `DATA`, and `AGENT`?
`scripts/triage.py` inspects `results/eval_report.json` and applies three ordered rules:
1. **`TOOL`:** Any entry in `tool_errors` or error/fatal line in the trace (excluding intentional `tool_failure` cases).
2. **`DATA`:** Any `expected_sources` policy ID missing from `retrieved_doc_ids`.
3. **`AGENT`:** Context and tools were healthy, yet intent, keywords, or citations failed deterministic checks.
It writes `FAILURES.md` with root-cause counts, one-line explanations, and execution traces.

### 9. How do you handle LLM rate limits and secret hygiene?
- **Secrets:** `config.py` uses `pydantic-settings` and `SecretStr` and attaches `SecretRedactingFilter` to root logging, replacing raw secret strings, `Bearer ...` tokens, and `X-API-Key` values with `[REDACTED]`. Integration tests assert zero secret leakage in captured logs.
- **Rate limits:** `llm.py` enforces temperature `0` (note: `gemini-3.5-flash-lite` logs a warning that it ignores `temperature` and uses fixed defaults), a configurable inter-call delay (`--delay`), retry-after parsing for Groq/Gemini `429` messages, and resumable cassette recording (`reuse_recorded=True`).

### 10. What are the main limits of this project?
- **Self-made synthetic data:** All 25 policy docs, 200 tickets, 40 retrieval questions, and 45 golden cases were written by me—no real company tickets or domain-expert reviews.
- **Free-tier model limits:** Only Gemini (`gemini-3.5-flash-lite`) completed all 45 live cases (`45/45`). Groq (`openai/gpt-oss-20b`) hit its 100 requests/day free-tier cap after 23 pre-fix cases (`13/23` in the task log; no saved report in `results/`).
- **Simplified runtime plumbing:** `HelpdeskMCPClient` calls the REST/Docs service layers directly in-process instead of spawning stdio/Streamable HTTP `MCPServer` subprocesses per request, and `OAuthTokenStore` is in-memory (resets on restart).
- **Deterministic entity matching for ontology:** `ontology/queries.py` matches question keywords/IDs against SPARQL query outputs rather than generating arbitrary SPARQL dynamically.

---

## Step 4: Gaps & Recruiter Caution List

### Claims a Recruiter Might Doubt (Be Prepared to Qualify Honestly)
1. **`45/45 (100%)` pass rate:** A strong engineer will ask *"Did you tune the golden tests and prompts on the same 45 cases?"* — Answer **yes**. There is no held-out validation split, and all data is synthetic.
2. **Project name mismatch:** You asked for **`TraceDesk`**, while the codebase is **`HelpdeskGraph`**. Rename before sharing the repo link.
3. **Only one LLM completed the full 45-case eval:** `evals/cassettes/` and `evals/baseline.json` come from `gemini-3.5-flash-lite` only. Do **not** claim a completed Groq vs. Gemini comparison.
4. **No Git commit history in this folder:** There is no `.git` directory yet locally, and GitHub Actions workflows (`.github/workflows/ci.yml`, `live-eval.yml`) have not yet been shown running on GitHub's servers.
5. **In-process MCP client vs. network/stdio MCP transport:** `MCPServer` wrappers exist and expose the 6 tools, but `HelpdeskMCPClient` invokes `TicketsAPIClient` and `DocsService` directly in-process for speed and test reliability.
6. **Before/after `77.78% → 100%` not saved as a repo artifact:** Only exists in the prior task stdout log (`task-255.log`), so keep it out of resume bullets unless you re-run and commit both reports.
7. **Deterministic temperature caveat:** `gemini-3.5-flash-lite` emits a warning that it ignores `temperature=0` and uses fixed sampling defaults.

### Qualcomm Job Keywords NOT Covered by This Project (Do NOT Claim)
- **Workflow orchestration engines:** `Temporal`, `Airflow` (not used).
- **Milvus / pgvector:** Only `ChromaDB` is used.
- **Open-source AI/agent tooling contributions:** This is a standalone personal project, not upstream PRs to open-source repos.
- **Enterprise / production scale:** Synthetic local SQLite + 25 markdown docs; do not write *"enterprise"* or *"production"*.
- **Senior-engineer / domain-expert collaboration:** No discovery sessions with real domain experts, no stakeholder review of golden dataset entries or ontology entries.
- **Skill/task maps and archetype classifications:** Workflow docs exist (`docs/ARCHITECTURE.md`, `docs/DECISIONS.md`), not formal team skill/task maps or agent archetypes.
- **Cloud-deployed CI/CD & secret-managed live evals:** `live-eval.yml` is written but not yet executed in GitHub Actions with real repository secrets.
- **Degree / prior internship / ML coursework:** Those come from your own background, not this project.
