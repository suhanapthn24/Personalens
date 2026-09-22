"""POST /experiments/log -- evaluation-framework logging (section 39)."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.api.deps import get_store
from app.core.logging import get_logger, log_event

router = APIRouter(prefix="/experiments", tags=["experiments"])
logger = get_logger("experiments")


class ExperimentLogIn(BaseModel):
    model_version: str
    condition: str  # activity_only | vector_rag | kg_only | personalens
    prediction: dict[str, Any] | None = None
    outcome: dict[str, Any] | None = None
    metrics: dict[str, Any] | None = None


@router.post("/log", status_code=201)
def log_experiment(payload: ExperimentLogIn, store=Depends(get_store)):
    experiment_id = str(uuid.uuid4())
    if not hasattr(store, "experiments"):
        store.experiments = {}
    store.experiments[experiment_id] = {**payload.model_dump(), "created_at": datetime.now(timezone.utc).isoformat()}
    log_event(logger, "experiment_logged", condition=payload.condition, model_version=payload.model_version)
    return {"experiment_id": experiment_id, "status": "logged"}
