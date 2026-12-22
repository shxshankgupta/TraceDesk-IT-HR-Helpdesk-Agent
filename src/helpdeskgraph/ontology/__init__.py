"""Knowledge Placement Decisions (Ontology vs. RAG Index vs. Prompt).

Rule applied consistently across all 15 facts:
- Stable structured relations -> **Ontology** (deterministic SPARQL lookup)
- Long, nuanced, or frequently updated prose -> **RAG index** (semantic retrieval + citations)
- Short, fixed agent behavior rules -> **Prompt** (always-on control plane)
"""
