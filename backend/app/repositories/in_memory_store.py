"""
Process-local repository used by the API layer to hold live
LearnerConceptState / ConceptGraph / VectorStore objects during a request,
backed by the SQLAlchemy session for persistence between requests. Kept
separate from the ORM models so the pure app.ml / app.graph / app.probing
/ app.recommendation modules never import SQLAlchemy directly -- they
operate on their own plain dataclasses (LearnerConceptState, ConceptGraph)
regardless of how those are loaded from or saved to Postgres/Neo4j.

This module also serves as the seedable, dependency-free store used by
the demo/seed scripts and by API route handlers before a full ORM-backed
repository implementation is wired to a running Postgres instance --
useful for local development without Docker.
"""
from __future__ import annotations

from datetime import datetime, timezone

from app.graph.graph_algorithms import ConceptGraph
from app.ml.learner_model import EvidenceEvent, LearnerConceptState
from app.retrieval.vector_store import VectorStore


class InMemoryStore:
    def __init__(self, vector_store: VectorStore):
        self.graph = ConceptGraph()
        self.learner_states: dict[tuple[str, str], LearnerConceptState] = {}
        self.vector_store = vector_store
        self.assessment_items: dict[str, dict] = {}
        self.documents: dict[str, dict] = {}
        self.concepts: dict[str, dict] = {}  # concept_id -> {name, course_id}

    def get_or_create_state(self, user_id: str, concept_id: str) -> LearnerConceptState:
        key = (user_id, concept_id)
        if key not in self.learner_states:
            self.learner_states[key] = LearnerConceptState(user_id=user_id, concept_id=concept_id)
        return self.learner_states[key]

    def states_for_user(self, user_id: str) -> list[LearnerConceptState]:
        return [s for (u, c), s in self.learner_states.items() if u == user_id]

    def add_concept(self, concept_id: str, name: str, course_id: str, user_id: str = "demo_user") -> None:
        if concept_id not in self.concepts:
            self.concepts[concept_id] = {"name": name, "course_id": course_id}
            self.graph.add_concept(concept_id)

    def add_relation(self, source_id: str, relation: str, target_id: str) -> None:
        self.graph.add_relation(source_id, relation, target_id)

    def add_document(
        self, document_id: str, filename: str, status: str, chunk_count: int,
        course_id: str = "ml101", user_id: str = "demo_user",
    ) -> None:
        existing = self.documents.get(document_id, {})
        self.documents[document_id] = {
            "filename": filename, "status": status, "chunk_count": chunk_count,
            "course_id": course_id, "uploaded_at": existing.get("uploaded_at", datetime.now(timezone.utc)),
        }

    def add_assessment_item(self, probe_id: str, item: dict) -> None:
        self.assessment_items[probe_id] = item

    def record_evidence(self, user_id: str, concept_id: str, event: EvidenceEvent) -> LearnerConceptState:
        state = self.get_or_create_state(user_id, concept_id)
        state.apply_evidence(event)
        return state
