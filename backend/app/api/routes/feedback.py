"""POST /feedback"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends

from app.api.deps import get_store
from app.core.logging import get_logger, log_event
from app.schemas.api_schemas import FeedbackIn

router = APIRouter(prefix="/feedback", tags=["feedback"])
logger = get_logger("feedback")


@router.post("", status_code=201)
def submit_feedback(payload: FeedbackIn, store=Depends(get_store)):
    feedback_id = str(uuid.uuid4())
    if not hasattr(store, "feedback"):
        store.feedback = {}
    store.feedback[feedback_id] = {**payload.model_dump(), "created_at": datetime.now(timezone.utc).isoformat()}
    log_event(logger, "feedback_submitted", target_type=payload.target_type, rating=payload.rating)
    return {"feedback_id": feedback_id, "status": "stored"}
