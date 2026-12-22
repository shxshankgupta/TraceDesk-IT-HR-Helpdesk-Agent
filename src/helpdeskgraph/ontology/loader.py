"""OWL/RDF ontology loader built on rdflib."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from rdflib import Graph, Namespace

from helpdeskgraph.config import PROJECT_ROOT

ONTOLOGY_PATH = PROJECT_ROOT / "ontology" / "helpdesk.ttl"
QUERIES_DIR = PROJECT_ROOT / "ontology" / "queries"
HD = Namespace("https://northstarcorp.internal/ontology/helpdesk#")


def load_ontology(path: Path | str = ONTOLOGY_PATH) -> Graph:
    """Parse the Turtle ontology file into an ``rdflib.Graph``."""
    target = Path(path)
    if not target.is_file():
        raise FileNotFoundError(f"Ontology file not found: {target}")
    graph = Graph()
    graph.parse(str(target), format="turtle")
    return graph


@lru_cache(maxsize=1)
def get_ontology_graph() -> Graph:
    """Return a cached graph loaded from the default ontology file."""
    return load_ontology()
