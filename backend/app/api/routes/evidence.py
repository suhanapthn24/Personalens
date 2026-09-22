"""POST /evidence"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import get_store
from app.core.logging import get_logger, log_event
from app.ml.learner_model import EvidenceEvent, EvidenceType
from app.schemas.api_schemas import EvidenceEventIn

router = APIRouter(prefix="/evidence", tags=["evidence"])
logger = get_logger("evidence")


@router.post("", status_code=201)
def record_evidence(payload: EvidenceEventIn, store=Depends(get_store)):
    if payload.concept_id not in store.concepts:
        raise HTTPException(status_code=404, detail=f"Unknown concept '{payload.concept_id}'")
    state = store.record_evidence(payload.user_id, payload.concept_id, EvidenceEvent(
        evidence_type=EvidenceType(payload.evidence_type), correct=payload.correct,
        magnitude=payload.magnitude, quality=payload.quality, source_id=payload.source_id,
    ))
    log_event(logger, "evidence_event", user_id=payload.user_id, concept_id=payload.concept_id,
              evidence_type=payload.evidence_type, correct=payload.correct)
    return state.to_dict()
