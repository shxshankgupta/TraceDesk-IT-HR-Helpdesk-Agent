"""Validate ontology/helpdesk.ttl and all SPARQL queries in ontology/queries/.

Checks performed:
  1. Turtle file parses cleanly.
  2. At least 6 required classes and 5 required properties exist.
  3. At least 40 individuals exist.
  4. Every individual has rdfs:label and all class-specific required properties.
  5. No dangling references (every object value of ontology properties is declared).
  6. Every *.rq query returns at least 1 row.

Exits with code 1 and clear error details on any violation.
"""

from __future__ import annotations

import sys
from pathlib import Path

from rdflib import OWL, RDF, RDFS, URIRef

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from helpdeskgraph.ontology.loader import HD, ONTOLOGY_PATH, QUERIES_DIR, load_ontology  # noqa: E402
from helpdeskgraph.ontology.queries import list_query_files, run_sparql_file  # noqa: E402

REQUIRED_CLASSES = ("Team", "System", "TicketType", "Priority", "Policy", "Role")
REQUIRED_PROPERTIES = ("ownedBy", "handles", "appliesTo", "escalatesTo", "hasSLAHours")

REQUIRED_PROPS_BY_CLASS: dict[str, tuple[str, ...]] = {
    "Team": ("handles", "escalatesTo"),
    "System": ("ownedBy",),
    "TicketType": ("ownedBy", "escalatesTo", "hasDefaultPriority"),
    "Priority": ("hasSLAHours",),
    "Policy": ("ownedBy", "appliesTo", "docId"),
    "Role": (),
}


def main() -> int:
    errors: list[str] = []

    print(f"Validating ontology: {ONTOLOGY_PATH}")
    try:
        graph = load_ontology(ONTOLOGY_PATH)
    except Exception as exc:
        print(f"FAIL: Could not parse ontology: {exc}")
        return 1

    print(f"  Parsed {len(graph)} triples.")

    # Check required classes
    for cls_name in REQUIRED_CLASSES:
        uri = HD[cls_name]
        if (uri, RDF.type, OWL.Class) not in graph:
            errors.append(f"Missing required class: :{cls_name}")

    # Check required properties
    for prop_name in REQUIRED_PROPERTIES:
        uri = HD[prop_name]
        is_obj = (uri, RDF.type, OWL.ObjectProperty) in graph
        is_data = (uri, RDF.type, OWL.DatatypeProperty) in graph
        if not (is_obj or is_data):
            errors.append(f"Missing required property: :{prop_name}")

    # Collect declared individuals by required class
    individuals: dict[URIRef, str] = {}
    for cls_name in REQUIRED_CLASSES:
        cls_uri = HD[cls_name]
        for subj in graph.subjects(RDF.type, cls_uri):
            if isinstance(subj, URIRef):
                individuals[subj] = cls_name

    print(f"  Found {len(individuals)} typed individuals.")
    if len(individuals) < 40:
        errors.append(f"Expected at least 40 individuals, found {len(individuals)}")

    # Validate labels & required properties per individual
    for ind_uri, cls_name in sorted(individuals.items(), key=lambda item: str(item[0])):
        labels = list(graph.objects(ind_uri, RDFS.label))
        if not labels or not any(str(lbl).strip() for lbl in labels):
            errors.append(f"Individual {ind_uri} (:{cls_name}) is missing rdfs:label")
        for req_prop in REQUIRED_PROPS_BY_CLASS[cls_name]:
            vals = list(graph.objects(ind_uri, HD[req_prop]))
            if not vals:
                errors.append(
                    f"Individual {ind_uri} (:{cls_name}) is missing required property :{req_prop}"
                )

    # Check for dangling references on object properties
    obj_props = set(graph.subjects(RDF.type, OWL.ObjectProperty))
    for prop in sorted(obj_props, key=str):
        if not str(prop).startswith(str(HD)):
            continue
        for subj, obj in graph.subject_objects(prop):
            if isinstance(obj, URIRef) and obj not in individuals:
                errors.append(
                    f"Dangling reference: {subj} --{prop}--> {obj} (not a declared individual)"
                )

    # Run all SPARQL queries
    query_files = list_query_files(QUERIES_DIR)
    if len(query_files) < 5:
        errors.append(f"Expected at least 5 SPARQL queries in {QUERIES_DIR}, found {len(query_files)}")

    for qf in query_files:
        try:
            rows = run_sparql_file(qf, graph=graph)
        except Exception as exc:
            errors.append(f"SPARQL query {qf.name} failed: {exc}")
            continue
        print(f"  Query {qf.name}: {len(rows)} rows")
        if len(rows) < 1:
            errors.append(f"SPARQL query {qf.name} returned 0 rows")

    if errors:
        print("\nONTOLOGY VALIDATION FAILED:")
        for err in errors:
            print(f"  - {err}")
        return 1

    print("\nPASS: Ontology validation succeeded with 0 errors.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
