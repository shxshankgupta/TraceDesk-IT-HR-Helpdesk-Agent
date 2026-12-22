# Knowledge Placement Decisions

**Decision Rule**
- **Ontology (`ontology/helpdesk.ttl`)**: Stable, structured entity relationships (owners, SLAs, escalation targets, role applicability) that require exact, zero-hallucination lookups.
- **RAG index (`data/docs/*.md` in ChromaDB)**: Long-form, nuanced, or periodically revised policy text requiring semantic search and source citations.
- **Prompt (`src/helpdeskgraph/nodes/*.py`)**: Short, fixed behavioral guardrails and output-format rules that apply to every turn.

| # | Fact | Goes in (Ontology / RAG index / Prompt) | Reason | Open question |
|---|---|---|---|---|
| 1 | GlobalProtect VPN is owned by Network Engineering and escalates to Site Reliability Engineering | Ontology | Stable organizational ownership relation queried across many tickets and incidents | Should regional VPN gateways have distinct sub-owners? |
| 2 | P1=1h, P2=4h, P3=24h, P4=48h SLA hour targets | Ontology | Exact numeric values joined deterministically with priorities and ticket types | Are SLA clocks measured in business hours or 24/7 wall-clock hours for P3/P4? |
| 3 | Escalation path for `SECURITY_INCIDENT` goes from Information Security to Legal & Compliance | Ontology | Structured routing graph where hallucinating the wrong team causes compliance risk | Should severity-specific sub-paths (e.g., PII vs. malware) live as subclasses? |
| 4 | Which ticket types each team handles (e.g., IAM handles `PASSWORD_RESET` and `ACCESS_REQUEST`) | Ontology | Many-to-many relation used directly by ticket routing and validation logic | How should co-owned workflows (`ONBOARDING`) represent primary vs. secondary owners? |
| 5 | Which employee roles each policy applies to (e.g., `POL-019` applies to Contractors and Managers) | Ontology | Structured applicability mapping ideal for filtering and auditing coverage | Do regional entities (US/UK/IN) require jurisdiction role subclasses? |
| 6 | Detailed VPN MFA rules, idle timeout (4h), and restricted-country travel exceptions (`POL-001`) | RAG index | Multi-paragraph operational prose with exceptions that evolve as security posture changes | When travel restrictions change monthly, how fast must the index re-ingest? |
| 7 | Laptop hardware tiers (M3 Air, M4 Pro, M4 Max) and 36-month refresh logistics (`POL-002`) | RAG index | Model specs and pricing change annually; users ask natural-language comparisons | Should SKU pricing tables move to a structured JSON catalog later? |
| 8 | Domestic ($75/day) vs. international ($100/day) meal caps and receipt itemization rules (`POL-006`) | RAG index | Contains nuanced edge cases (alcohol exceptions, high-cost city lists) needing verbatim quotes | Should FX conversion rates be pulled from a live Finance API? |
| 9 | Annual leave accrual (20→25 days), carryover (5 days until March 31), and parental leave blocks (`POL-005`) | RAG index | Lengthy policy prose with statutory exceptions (e.g., California payout rules) | Should country-specific addenda be split into separate docs for higher retrieval precision? |
| 10 | Progressive production canary rollout (5% → 25% → 100%) and freeze window dates (`POL-017`) | RAG index | Explanatory engineering guidance updated yearly with calendar summit dates | Should active freeze-window booleans come from a calendar tool instead? |
| 11 | Never invent answers when a tool fails; always report the real tool error clearly | Prompt | Universal behavioral invariant needed on every single invocation regardless of topic | Should error phrasing vary for end users vs. IT admins? |
| 12 | Politely refuse out-of-scope questions (weather, recipes, coding puzzles, sports) | Prompt | Fixed scope boundary defining the assistant's persona and intent classifier | Where is the exact boundary for general IT troubleshooting not in docs? |
| 13 | Every factual claim in policy answers must cite a verified doc ID (`POL-XXX`) | Prompt | Output grounding contract enforced jointly by the generation and verify nodes | Should answers also cite specific section headings when chunks are long? |
| 14 | Return strictly valid JSON matching the classify and verify schemas at temperature 0 | Prompt | Fixed protocol requirement for downstream LangGraph state transitions | How should the agent handle providers that occasionally wrap JSON in markdown fences? |
| 15 | Never print, echo, or leak API keys, bearer tokens, or internal credentials in responses | Prompt | Short, non-negotiable security guardrail enforced on every turn alongside log redaction | Should a secondary regex DLP scrubber also run on final `draft_answer` strings? |
