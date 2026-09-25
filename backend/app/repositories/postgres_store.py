"""
Postgres + Neo4j-backed store.

Same public interface as InMemoryStore (which it subclasses): route
handlers call add_concept/add_relation/add_document/add_assessment_item/
record_evidence without knowing whether they're talking to this class or
the pure in-memory fallback. This class additionally writes through to
Postgres (concept/document/evidence/state -- the frequently-changing,
relationally-queried data) and Neo4j (concept/relation structure -- see
docs/database.md for why the split), and reloads that state on startup so
a backend restart doesn't wipe the learner's progress.

Postgres connection failures are NOT handled here -- the constructor lets
them raise, and app/api/deps.py falls back to InMemoryStore entirely if
construction fails (Postgres holds concepts/documents/evidence/state, so
there's nothing usable to salvage without it). Neo4j failures ARE handled
here and degrade independently: Neo4j only holds concept relation
structure (see docs/database.md for why the split), so if it's unreachable
(or goes down later), this store keeps working off Postgres alone --
concepts, documents and mastery state stay intact, just without
prerequisite/relation edges until Neo4j comes back. Losing Neo4j must never
also lose everything Postgres already has.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.db import SessionLocal, init_db
from app.core.logging import get_logger
from app.graph.neo4j_service import Neo4jGraphService
from app.ml.learner_model import EvidenceEvent, LearnerConceptState
from app.models.orm import AssessmentItem, Concept, Course, Document, EvidenceEventORM, LearnerConceptStateORM, User
from app.repositories.in_memory_store import InMemoryStore
from app.retrieval.vector_store import VectorStore

logger = get_logger("postgres_store")


class PersistentStore(InMemoryStore):
    def __init__(self, vector_store: VectorStore, neo4j_uri: str, neo4j_user: str, neo4j_password: str):
        super().__init__(vector_store=vector_store)
        init_db()
        self._session: Session = SessionLocal()
        self._neo4j: Neo4jGraphService | None = None
        try:
            neo4j = Neo4jGraphService(neo4j_uri, neo4j_user, neo4j_password)
            neo4j.ensure_constraints()
            self._neo4j = neo4j
        except Exception as exc:
            logger.warning(f"Neo4j unreachable, continuing on Postgres alone (no relation edges until it recovers): {exc}")
        self._load_existing_state()

    def close(self) -> None:
        self._session.close()
        if self._neo4j is not None:
            self._neo4j.close()

    # -- internal helpers ---------------------------------------------------

    def _get_or_create_user(self, user_id: str) -> User:
        user = self._session.query(User).filter_by(email=user_id).one_or_none()
        if user is None:
            user = User(name=user_id, email=user_id)
            self._session.add(user)
            self._session.commit()
        return user

    def _get_or_create_course(self, course_id: str, owner: User) -> Course:
        course = self._session.query(Course).filter_by(title=course_id).one_or_none()
        if course is None:
            course = Course(user_id=owner.id, title=course_id)
            self._session.add(course)
            self._session.commit()
        return course

    def _find_concept_row(self, concept_id: str) -> Concept | None:
        # concept_id (the normalized name) is treated as globally unique across
        # courses at the app layer -- see InMemoryStore.concepts -- so a lookup
        # by normalized_name alone matches that assumption.
        return self._session.query(Concept).filter_by(normalized_name=concept_id).one_or_none()

    def _load_existing_state(self) -> None:
        for concept in self._session.query(Concept).all():
            self.concepts[concept.normalized_name] = {
                "name": concept.canonical_name, "course_id": concept.course.title,
            }
            self.graph.add_concept(concept.normalized_name)

        for document in self._session.query(Document).all():
            self.documents[document.id] = {
                "filename": document.filename, "status": document.status,
                "chunk_count": document.chunk_count,
                "course_id": document.course.title, "uploaded_at": document.uploaded_at,
            }

        for state_row in self._session.query(LearnerConceptStateORM).all():
            concept = self._session.get(Concept, state_row.concept_id)
            user = self._session.get(User, state_row.user_id)
            if concept is None or user is None:
                continue
            state = LearnerConceptState(
                user_id=user.email, concept_id=concept.normalized_name,
                alpha=state_row.alpha, beta=state_row.beta,
                last_validated_at=state_row.last_validated_at,
                evidence_count=state_row.evidence_count,
            )
            self.learner_states[(user.email, concept.normalized_name)] = state

        if self._neo4j is not None:
            for title in {c.title for c in self._session.query(Course).all()}:
                try:
                    graph = self._neo4j.fetch_course_graph(title)
                except Exception as exc:
                    logger.warning(f"Could not preload graph structure for course '{title}': {exc}")
                    continue
                for node in graph.nodes:
                    self.graph.add_concept(node)
                for relation, sources in graph.edges.items():
                    for source, targets in sources.items():
                        for target in targets:
                            self.graph.add_relation(source, relation, target)

        logger.info(f"Loaded {len(self.concepts)} concepts and {len(self.learner_states)} learner states from Postgres/Neo4j")

    # -- write-through overrides --------------------------------------------

    def add_concept(self, concept_id: str, name: str, course_id: str, user_id: str = "demo_user") -> None:
        super().add_concept(concept_id, name, course_id)
        owner = self._get_or_create_user(user_id)
        course = self._get_or_create_course(course_id, owner)
        if self._find_concept_row(concept_id) is None:
            self._session.add(Concept(course_id=course.id, canonical_name=name, normalized_name=concept_id))
            self._session.commit()
        if self._neo4j is not None:
            self._neo4j.upsert_concept(concept_id, name, course_id)

    def add_relation(self, source_id: str, relation: str, target_id: str) -> None:
        super().add_relation(source_id, relation, target_id)
        if self._neo4j is not None:
            self._neo4j.upsert_relation(source_id, relation, target_id)

    def add_document(
        self, document_id: str, filename: str, status: str, chunk_count: int,
        course_id: str = "ml101", user_id: str = "demo_user",
    ) -> None:
        super().add_document(document_id, filename, status, chunk_count)
        owner = self._get_or_create_user(user_id)
        course = self._get_or_create_course(course_id, owner)
        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "txt"
        existing = self._session.get(Document, document_id)
        if existing is None:
            self._session.add(Document(
                id=document_id, course_id=course.id, user_id=owner.id,
                filename=filename, source_type=ext, status=status, chunk_count=chunk_count,
            ))
        else:
            existing.status = status
            existing.chunk_count = chunk_count
        self._session.commit()

    def add_assessment_item(self, probe_id: str, item: dict) -> None:
        super().add_assessment_item(probe_id, item)
        concept_row = self._find_concept_row(item.get("concept_id", ""))
        if concept_row is None or self._session.get(AssessmentItem, probe_id) is not None:
            return
        self._session.add(AssessmentItem(
            id=probe_id, concept_id=concept_row.id, question=item["question"],
            options=item.get("options"), answer_key=item["answer_key"],
            difficulty=item.get("difficulty", 0.5), source_chunk_ids=item.get("source_chunk_ids"),
        ))
        self._session.commit()

    def record_evidence(self, user_id: str, concept_id: str, event: EvidenceEvent) -> LearnerConceptState:
        state = super().record_evidence(user_id, concept_id, event)
        user = self._get_or_create_user(user_id)
        concept_row = self._find_concept_row(concept_id)
        if concept_row is None:
            logger.warning(f"record_evidence: concept '{concept_id}' has no Postgres row, skipping persistence")
            return state

        self._session.add(EvidenceEventORM(
            user_id=user.id, concept_id=concept_row.id, evidence_type=event.evidence_type.value,
            correct=event.correct, magnitude=event.magnitude, quality_weight=event.quality,
            source_id=event.source_id, timestamp=event.timestamp,
        ))

        state_row = self._session.query(LearnerConceptStateORM).filter_by(
            user_id=user.id, concept_id=concept_row.id,
        ).one_or_none()
        if state_row is None:
            state_row = LearnerConceptStateORM(user_id=user.id, concept_id=concept_row.id)
            self._session.add(state_row)
        state_row.alpha = state.alpha
        state_row.beta = state.beta
        state_row.mastery_mean = state.mastery
        state_row.evidence_count = state.evidence_count
        state_row.last_validated_at = state.last_validated_at
        self._session.commit()
        return state
