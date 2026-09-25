"""
SQLAlchemy ORM models for the PostgreSQL relational store.

Neo4j owns graph STRUCTURE (which concepts, which prerequisite edges).
PostgreSQL owns frequently-changing numeric learner state, evidence log,
assessment items/responses, recommendations, and experiment/feedback
records -- entities that need transactional consistency and are queried
relationally (joins, aggregates) rather than traversed structurally.
This split is explained further in docs/database.md.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint, Index
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    id = Column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    name = Column(String(200), nullable=False)
    email = Column(String(320), unique=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=_now, nullable=False)

    courses = relationship("Course", back_populates="owner", cascade="all, delete-orphan")


class Course(Base):
    __tablename__ = "courses"
    id = Column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    user_id = Column(UUID(as_uuid=False), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(300), nullable=False)
    created_at = Column(DateTime(timezone=True), default=_now, nullable=False)

    owner = relationship("User", back_populates="courses")
    concepts = relationship("Concept", back_populates="course", cascade="all, delete-orphan")
    documents = relationship("Document", back_populates="course", cascade="all, delete-orphan")


class Concept(Base):
    __tablename__ = "concepts"
    id = Column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    course_id = Column(UUID(as_uuid=False), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True)
    canonical_name = Column(String(300), nullable=False)
    normalized_name = Column(String(300), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), default=_now, nullable=False)

    course = relationship("Course", back_populates="concepts")

    __table_args__ = (UniqueConstraint("course_id", "normalized_name", name="uq_concept_per_course"),)


class Document(Base):
    __tablename__ = "documents"
    id = Column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    course_id = Column(UUID(as_uuid=False), ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(UUID(as_uuid=False), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    filename = Column(String(500), nullable=False)
    source_type = Column(String(20), nullable=False)  # pdf | pptx | docx | txt
    status = Column(String(30), nullable=False, default="uploaded")  # uploaded|processing|processed|failed
    error_message = Column(Text, nullable=True)
    chunk_count = Column(Integer, nullable=False, default=0)
    uploaded_at = Column(DateTime(timezone=True), default=_now, nullable=False)

    course = relationship("Course", back_populates="documents")
    chunks = relationship("Chunk", back_populates="document", cascade="all, delete-orphan")


class Chunk(Base):
    __tablename__ = "chunks"
    id = Column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    document_id = Column(UUID(as_uuid=False), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    text = Column(Text, nullable=False)
    page_or_slide = Column(Integer, nullable=True)
    vector_store_id = Column(String(64), nullable=True)  # id used in FAISS metadata

    document = relationship("Document", back_populates="chunks")


class LearnerConceptStateORM(Base):
    """Persisted snapshot of app.ml.learner_model.LearnerConceptState."""
    __tablename__ = "learner_concept_state"
    id = Column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    user_id = Column(UUID(as_uuid=False), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    concept_id = Column(UUID(as_uuid=False), ForeignKey("concepts.id", ondelete="CASCADE"), nullable=False)
    alpha = Column(Float, nullable=False, default=1.0)
    beta = Column(Float, nullable=False, default=1.0)
    mastery_mean = Column(Float, nullable=False, default=0.5)
    uncertainty = Column(Float, nullable=False, default=1.0)
    confidence = Column(Float, nullable=False, default=0.0)
    evidence_count = Column(Integer, nullable=False, default=0)
    last_validated_at = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(DateTime(timezone=True), default=_now, onupdate=_now, nullable=False)

    __table_args__ = (
        UniqueConstraint("user_id", "concept_id", name="uq_learner_concept"),
        Index("ix_learner_concept_user", "user_id"),
    )


class EvidenceEventORM(Base):
    __tablename__ = "evidence_events"
    id = Column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    user_id = Column(UUID(as_uuid=False), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    concept_id = Column(UUID(as_uuid=False), ForeignKey("concepts.id", ondelete="CASCADE"), nullable=False, index=True)
    evidence_type = Column(String(30), nullable=False)  # performance|behaviour|self_report|content|structural
    correct = Column(Boolean, nullable=True)
    magnitude = Column(Float, nullable=False, default=1.0)
    quality_weight = Column(Float, nullable=False, default=1.0)
    source_id = Column(String(200), nullable=True)  # probe_id / chunk_id / doc_id
    timestamp = Column(DateTime(timezone=True), default=_now, nullable=False)


class AssessmentItem(Base):
    __tablename__ = "assessment_items"
    id = Column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    concept_id = Column(UUID(as_uuid=False), ForeignKey("concepts.id", ondelete="CASCADE"), nullable=False, index=True)
    question = Column(Text, nullable=False)
    options = Column(JSONB, nullable=True)  # null for short-answer
    answer_key = Column(Text, nullable=False)
    difficulty = Column(Float, nullable=False, default=0.5)
    source_chunk_ids = Column(JSONB, nullable=True)
    version = Column(Integer, nullable=False, default=1)
    created_at = Column(DateTime(timezone=True), default=_now, nullable=False)


class AssessmentResponse(Base):
    __tablename__ = "assessment_responses"
    id = Column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    user_id = Column(UUID(as_uuid=False), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    item_id = Column(UUID(as_uuid=False), ForeignKey("assessment_items.id", ondelete="CASCADE"), nullable=False)
    response = Column(Text, nullable=False)
    correctness = Column(Boolean, nullable=False)
    timestamp = Column(DateTime(timezone=True), default=_now, nullable=False)


class Recommendation(Base):
    __tablename__ = "recommendations"
    id = Column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    user_id = Column(UUID(as_uuid=False), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    concept_id = Column(UUID(as_uuid=False), ForeignKey("concepts.id", ondelete="CASCADE"), nullable=False)
    action = Column(String(500), nullable=False)
    priority = Column(Float, nullable=False)
    predicted_risk = Column(Float, nullable=False)
    reasons = Column(JSONB, nullable=False)
    created_at = Column(DateTime(timezone=True), default=_now, nullable=False)


class Experiment(Base):
    __tablename__ = "experiments"
    id = Column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    model_version = Column(String(50), nullable=False)
    condition = Column(String(100), nullable=False)  # activity_only|vector_rag|kg_only|personalens
    prediction = Column(JSONB, nullable=True)
    outcome = Column(JSONB, nullable=True)
    metrics = Column(JSONB, nullable=True)
    created_at = Column(DateTime(timezone=True), default=_now, nullable=False)


class Feedback(Base):
    __tablename__ = "feedback"
    id = Column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    user_id = Column(UUID(as_uuid=False), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    target_type = Column(String(50), nullable=False)  # recommendation|explanation|probe
    target_id = Column(UUID(as_uuid=False), nullable=True)
    rating = Column(Integer, nullable=True)  # 1-5
    comment = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=_now, nullable=False)
