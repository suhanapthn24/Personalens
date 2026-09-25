"""Pydantic request/response schemas for the REST API."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class DocumentUploadResponse(BaseModel):
    document_id: str
    filename: str
    status: str
    chunk_count: int
    concept_count: int


class DocumentOut(BaseModel):
    document_id: str
    filename: str
    status: str
    chunk_count: int
    uploaded_at: datetime | None


class ConceptOut(BaseModel):
    id: str
    name: str
    mastery: float
    confidence: float
    uncertainty: float
    evidence_count: int
    last_validated_at: datetime | None


class ConceptStateOut(BaseModel):
    concept_id: str
    mastery: float
    confidence: float
    uncertainty: float
    reasons: list[str]
    alpha: float
    beta: float
    evidence_count: int
    last_validated_at: datetime | None


class GraphNeighbourhoodOut(BaseModel):
    concept_id: str
    prerequisites: list[str]
    downstream: list[str]
    importance: float


class CourseGraphNodeOut(BaseModel):
    id: str
    name: str
    mastery: float
    confidence: float
    uncertainty: float
    importance: float


class CourseGraphEdgeOut(BaseModel):
    source: str
    target: str
    relation: str


class CourseGraphOut(BaseModel):
    nodes: list[CourseGraphNodeOut]
    edges: list[CourseGraphEdgeOut]


class EvidenceEventIn(BaseModel):
    user_id: str
    concept_id: str
    evidence_type: Literal["performance", "behaviour", "self_report", "content", "structural"]
    correct: bool | None = None
    magnitude: float = Field(default=1.0, ge=0.0, le=1.0)
    quality: float = Field(default=1.0, ge=0.0, le=1.0)
    source_id: str | None = None


class ProbeOut(BaseModel):
    probe_id: str
    concept_id: str
    question: str
    options: list[str] | None
    difficulty: float
    probe_score: float
    reasons: list[str]


class ProbeSubmitIn(BaseModel):
    user_id: str
    response: str


class ProbeSubmitOut(BaseModel):
    correct: bool
    before: ConceptStateOut
    after: ConceptStateOut
    propagated_effects: list[dict[str, Any]]


class RecommendationOut(BaseModel):
    concept_id: str
    action: str
    priority: float
    predicted_risk: float
    reasons: list[str]


class ChatIn(BaseModel):
    user_id: str
    message: str


class ChatOut(BaseModel):
    response: str
    grounded_on: dict[str, Any]


class FeedbackIn(BaseModel):
    user_id: str
    target_type: Literal["recommendation", "explanation", "probe"]
    target_id: str | None = None
    rating: int | None = Field(default=None, ge=1, le=5)
    comment: str | None = None
