"""SPARQL query helpers for deterministic ontology lookups."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from rdflib import Graph

from helpdeskgraph.ontology.loader import QUERIES_DIR, get_ontology_graph


def run_sparql_query(graph: Graph, query_text: str) -> list[dict[str, str]]:
    """Execute a SPARQL SELECT query and return rows as string dictionaries."""
    results = graph.query(query_text)
    var_names = [str(v) for v in (results.vars or [])]
    rows: list[dict[str, str]] = []
    for row in results:
        row_dict: dict[str, str] = {}
        for idx, var in enumerate(var_names):
            val: Any = row[idx]  # type: ignore[index]
            row_dict[var] = "" if val is None else str(val)
        rows.append(row_dict)
    return rows


def run_sparql_file(query_path: Path | str, graph: Graph | None = None) -> list[dict[str, str]]:
    """Load and execute a ``.rq`` file against ``graph``."""
    path = Path(query_path)
    query_text = path.read_text(encoding="utf-8")
    active = graph if graph is not None else get_ontology_graph()
    return run_sparql_query(active, query_text)


def list_query_files(queries_dir: Path | str = QUERIES_DIR) -> list[Path]:
    """Return all sorted ``*.rq`` query files."""
    return sorted(Path(queries_dir).glob("*.rq"))


def lookup_facts_for_question(question: str, graph: Graph | None = None) -> list[dict[str, str]]:
    """Return relevant structured ontology facts matching entities in ``question``.

    Performs deterministic case-insensitive matching against systems, teams,
    ticket types, priorities, and policy IDs in the RDF graph.
    """
    active = graph if graph is not None else get_ontology_graph()
    q_low = question.lower()
    facts: list[dict[str, str]] = []
    seen: set[tuple[tuple[str, str], ...]] = set()

    def _add(fact: dict[str, str]) -> None:
        key = tuple(sorted(fact.items()))
        if key not in seen:
            seen.add(key)
            facts.append(fact)

    # Match Systems
    for row in run_sparql_file(QUERIES_DIR / "01_system_owners.rq", active):
        sys_name = row.get("systemLabel", "")
        sys_tokens = [tok for tok in sys_name.lower().split() if len(tok) >= 3]
        if sys_name.lower() in q_low or (
            sys_tokens and any(tok in q_low for tok in sys_tokens if tok not in {"system", "grid", "travel"})
        ):
            _add({"kind": "system_owner", **row})

    # Match Priorities (P1..P4)
    for row in run_sparql_file(QUERIES_DIR / "02_priority_slas.rq", active):
        label = row.get("priorityLabel", "")
        short = label.split()[0].lower() if label else ""
        if short and (
            f" {short} " in f" {q_low} "
            or f" {short}," in f" {q_low} "
            or f" {short}?" in f" {q_low} "
            or "sla" in q_low
            and short in q_low
        ):
            _add({"kind": "priority_sla", **row})

    # Match Ticket Types
    for row in run_sparql_file(QUERIES_DIR / "03_ticket_escalation_paths.rq", active):
        tt = row.get("ticketTypeLabel", "")
        tt_spaced = tt.lower().replace("_", " ")
        if tt.lower() in q_low or tt_spaced in q_low:
            _add({"kind": "ticket_escalation", **row})

    # Match Policies by docId or keyword
    if "applies" in q_low or "pol-" in q_low or "role" in q_low:
        for row in run_sparql_file(QUERIES_DIR / "05_policies_by_role.rq", active):
            doc_id = row.get("docId", "").lower()
            if doc_id and doc_id in q_low:
                _add({"kind": "policy_role", **row})

    # Match Teams when asking what a team handles
    if "handle" in q_low or "own" in q_low or "escalat" in q_low or "team" in q_low:
        for row in run_sparql_file(QUERIES_DIR / "04_team_ticket_types.rq", active):
            team_name = row.get("teamLabel", "").lower()
            if team_name and (
                team_name in q_low
                or ("iam" in q_low and "identity" in team_name)
                or ("sre" in q_low and "reliability" in team_name)
                or ("hr" in q_low and "human resources" in team_name)
                or ("infosec" in q_low and "information security" in team_name)
            ):
                _add({"kind": "team_handles", **row})

    # If user explicitly asked about "sla" or "priority" with no specific P-level match, include all SLAs
    if ("sla" in q_low or "priorit" in q_low) and not any(f["kind"] == "priority_sla" for f in facts):
        for row in run_sparql_file(QUERIES_DIR / "02_priority_slas.rq", active):
            _add({"kind": "priority_sla", **row})

    return facts


def format_ontology_facts(facts: list[dict[str, str]]) -> str:
    """Format structured ontology facts as concise human-readable lines."""
    lines: list[str] = []
    for fact in facts:
        kind = fact.get("kind")
        if kind == "system_owner":
            esc = fact.get("escalationTeamLabel")
            suffix = f", escalates to {esc}" if esc else ""
            lines.append(f"- System '{fact['systemLabel']}' is owned by {fact['teamLabel']}{suffix}.")
        elif kind == "priority_sla":
            lines.append(f"- Priority '{fact['priorityLabel']}' has SLA target {fact['slaHours']} hours.")
        elif kind == "ticket_escalation":
            lines.append(
                f"- TicketType '{fact['ticketTypeLabel']}' is owned by {fact['ownerTeamLabel']}, "
                f"escalates to {fact['escalatesToTeamLabel']}, default priority "
                f"{fact['defaultPriorityLabel']} ({fact['slaHours']}h SLA)."
            )
        elif kind == "team_handles":
            lines.append(f"- Team '{fact['teamLabel']}' handles ticket type '{fact['ticketTypeLabel']}'.")
        elif kind == "policy_role":
            lines.append(
                f"- Policy {fact['docId']} ('{fact['policyLabel']}') is owned by "
                f"{fact['ownerTeamLabel']} and applies to role '{fact['roleLabel']}'."
            )
    return "\n".join(lines)
