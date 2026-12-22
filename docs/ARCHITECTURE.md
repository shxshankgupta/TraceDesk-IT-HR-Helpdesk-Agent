# HelpdeskGraph Architecture

HelpdeskGraph combines a **LangGraph** state machine, **persistent ChromaDB RAG**, an **OWL/RDF ontology**, **OAuth2-protected REST + MCP servers**, and a **deterministic regression evaluation harness**.

## End-to-End Flow

```mermaid
flowchart TD
    U[User Question] --> C[classify node<br/>Structured JSON Output]
    C --> R[retrieve node<br/>RAG + SPARQL]
    R --> A[act node<br/>MCP Tool Calls + Draft]
    A --> V[verify node<br/>Grounding + Citation + Tool-Error Gate]
    V -->|passed = true| O[Final Answer + Citations + Trace]
    V -->|passed = false & retries < 2| A
    V -->|passed = false & max retries| F[Honest Fallback:<br/>I could not confirm this]

    R -.-> D[(ChromaDB<br/>all-MiniLM-L6-v2)]
    R -.-> G[(OWL/RDF Ontology<br/>ontology/helpdesk.ttl)]
    A -.-> MCP[HelpdeskMCPClient]
    MCP --> TM[Tickets MCPServer]
    MCP --> DM[Docs MCPServer]
    TM -->|OAuth2 Bearer + X-API-Key| API[Tickets FastAPI + SQLite]
```

## Shared Graph State (`src/helpdeskgraph/state.py`)

| Field | Type | Purpose |
|---|---|---|
| `question` | `str` | Original user prompt |
| `intent` | `IntentType` | One of `policy_question`, `ticket_create`, `ticket_status`, `ticket_update`, `ontology_lookup`, `out_of_scope` |
| `classification` | `dict[str, Any]` | Structured JSON output (ticket ID, type, team, priority, status, search query) |
| `retrieved_chunks` | `list[dict[str, Any]]` | Top-K policy chunks returned from ChromaDB |
| `ontology_facts` | `list[dict[str, str]]` | Structured triples returned from SPARQL queries |
| `tool_calls` | `list[dict[str, Any]]` | MCP tool invocations requested by `act` |
| `tool_results` | `list[dict[str, Any]]` | Normalized tool responses (including typed error payloads) |
| `draft_answer` | `str` | Drafted or final user-facing answer |
| `citations` | `list[str]` | Validated `POL-XXX` document IDs cited in the answer |
| `verification` | `dict[str, Any]` | `passed`, `supported_by_context`, `citations_valid`, `tool_failures_disclosed`, `feedback` |
| `retries` | `int` | Retry counter for the `verify -> act` loop (bounded at `max_retries=2`) |
| `error` | `str \| None` | Explicit error message when any tool call fails |
| `trace` | `list[str]` | Chronological execution log consumed by CLI and `scripts/triage.py` |

## Authentication and Retry Flow

1. **OAuth2 Client Credentials (`rest/oauth.py`)**:
   - `TicketsAPIClient` posts `grant_type=client_credentials`, `client_id`, and `client_secret` to `/oauth/token`.
   - The server verifies credentials with constant-time `hmac.compare_digest` and issues a short-lived opaque bearer token (TTL 300s).
2. **Dual Protection (`rest/tickets_api.py`)**:
   - Every `/tickets` endpoint requires **both** `Authorization: Bearer <token>` and `X-API-Key: <key>`.
   - Secrets and issued tokens are registered in `SecretRedactingFilter` so they never appear in logs.
3. **401 Token Refresh**:
   - On HTTP `401`, `TicketsAPIClient` refreshes the OAuth2 token **exactly once** and retries the original call.
   - If the refreshed token still fails with `401`, it raises typed `AuthError`.
4. **Selective Retries (`tenacity`)**:
   - **Retried** (max 3 attempts, exponential backoff + jitter): HTTP `429`, `500`, `502`, `503`, `504`, `httpx.TimeoutException`, `httpx.NetworkError`.
   - **Never retried**: `400`, `403`, `404`, `422` validation errors.
   - Exhausted retries raise typed `RetryableError`; missing resources raise `NotFoundError`; invalid inputs raise `ToolError`.

## Record / Replay Layer (`src/helpdeskgraph/llm.py`)

- **Modes**: `live`, `record`, `replay`.
- **Keying**: SHA-256 digest of canonical JSON `(model, step, system_prompt, user_prompt)` truncated to 24 hex chars, stored in `evals/cassettes/<hash>.json`.
- **Safety**: In `replay` mode, a missing cassette immediately raises `MissingCassetteError` (never silently falls back to live calls).
- **Rate Limits**: Temperature is fixed at `0`; live calls enforce a minimum inter-call delay and exponential backoff with jitter on HTTP 429 / transient provider errors.

## Regression Gate and Triage

- `scripts/run_evals.py` scores all 45 golden cases **deterministically** (intent match, tool call match, required/forbidden substrings, valid citations). No LLM judge is used for pass/fail.
- The run exits with code `1` if overall pass rate drops by **more than 3 percentage points** below `evals/baseline.json` **or** any `critical: true` case fails.
- `scripts/triage.py` reads the eval JSON report and writes `FAILURES.md`, classifying each failure in priority order:
  1. **`TOOL`**: tool error recorded in `tool_errors` or trace.
  2. **`DATA`**: expected policy source doc missing from retrieved chunks.
  3. **`AGENT`**: context and tools were healthy, yet intent or answer failed checks.
