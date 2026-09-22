"""
Concept + relationship extraction from processed chunks.

Uses the LLM (via LLMProvider.complete_json) to propose candidate
concepts/relations, but this module -- not the LLM -- is the authority on
whether a candidate is accepted: it validates structure, normalises
names, deduplicates, and preserves provenance. A malformed or nonsensical
LLM response degrades gracefully to "no concepts extracted from this
chunk" rather than crashing ingestion for the whole document.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from app.ingestion.chunking import Chunk
from app.llm.base import LLMError, LLMProvider

EXTRACTION_SYSTEM_PROMPT = """You are a concept-extraction engine for an educational knowledge graph.
Given a chunk of course text, identify the key technical CONCEPTS it introduces or discusses,
and any PREREQUISITE relationships between concepts that are explicitly or strongly implied
by the text (e.g. "X builds on Y", "using Y from the previous chapter, we derive X").

Return JSON of the exact shape:
{
  "concepts": [{"name": "Concept Name"}],
  "relations": [{"source": "Concept A", "relation": "PREREQUISITE_OF", "target": "Concept B"}]
}
Only include relations you are reasonably confident about. Do not invent concepts not present in the text.
"""

# Generic stopwords/fragments the mock and low-quality LLM output tend to
# produce; a real system would rely more on the LLM's own judgement, but
# a small denylist protects against obviously useless "concepts" leaking
# into the graph (e.g. "The", sentence fragments, single common words).
_STOPWORD_CONCEPTS = {"the", "this", "these", "those", "it", "a", "an", "and", "or", "but"}


@dataclass
class ExtractedConcept:
    name: str
    normalized_name: str
    source_chunk_id: str
    source_doc_id: str


@dataclass
class ExtractedRelation:
    source: str
    relation: str
    target: str
    source_chunk_id: str


def normalize_concept_name(name: str) -> str:
    """Canonical key used for deduplication: lowercase, single-spaced, punctuation stripped."""
    cleaned = re.sub(r"[^\w\s]", "", name).strip().lower()
    return re.sub(r"\s+", " ", cleaned)


def _is_plausible_concept(name: str) -> bool:
    key = normalize_concept_name(name)
    if not key or key in _STOPWORD_CONCEPTS:
        return False
    if len(key) < 3 or len(key) > 80:
        return False
    if len(key.split()) > 6:
        return False  # likely a sentence fragment, not a concept name
    return True


def extract_concepts_from_chunk(chunk: Chunk, llm: LLMProvider) -> tuple[list[ExtractedConcept], list[ExtractedRelation]]:
    """
    Calls the LLM once per chunk (batching across chunks is a
    straightforward follow-on optimisation, intentionally left simple for
    MVP clarity), validates the structured response, and returns only
    concepts/relations that pass validation. Never raises on a malformed
    LLM response -- ingestion of the rest of the document must continue.
    """
    try:
        raw = llm.complete_json(EXTRACTION_SYSTEM_PROMPT, chunk.text, max_tokens=600)
    except LLMError:
        return [], []

    concepts: list[ExtractedConcept] = []
    seen_keys: set[str] = set()
    for item in raw.get("concepts", []) if isinstance(raw, dict) else []:
        name = item.get("name") if isinstance(item, dict) else None
        if not isinstance(name, str) or not _is_plausible_concept(name):
            continue
        key = normalize_concept_name(name)
        if key in seen_keys:
            continue
        seen_keys.add(key)
        concepts.append(
            ExtractedConcept(
                name=name.strip(),
                normalized_name=key,
                source_chunk_id=chunk.chunk_id,
                source_doc_id=chunk.doc_id,
            )
        )

    valid_names = {c.normalized_name for c in concepts}
    relations: list[ExtractedRelation] = []
    ALLOWED_RELATIONS = {"PREREQUISITE_OF", "RELATED_TO", "DEPENDS_ON"}
    for item in raw.get("relations", []) if isinstance(raw, dict) else []:
        if not isinstance(item, dict):
            continue
        source, relation, target = item.get("source"), item.get("relation"), item.get("target")
        if not all(isinstance(x, str) for x in (source, relation, target)):
            continue
        if relation not in ALLOWED_RELATIONS:
            continue
        if normalize_concept_name(source) not in valid_names or normalize_concept_name(target) not in valid_names:
            continue  # only accept relations between concepts we actually extracted from this chunk
        relations.append(
            ExtractedRelation(source=source, relation=relation, target=target, source_chunk_id=chunk.chunk_id)
        )

    return concepts, relations
