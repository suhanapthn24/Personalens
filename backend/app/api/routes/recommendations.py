"""GET /recommendations -- deterministic ranking recomputed from current learner state."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends

from app.api.deps import get_store
from app.core.config import get_settings
from app.graph.graph_algorithms import graph_importance
from app.ml.uncertainty import compute_uncertainty, confidence_from_uncertainty
from app.recommendation.recommendation_engine import RecommendationInput, compute_recommendations
from app.schemas.api_schemas import RecommendationOut

router = APIRouter(prefix="/recommendations", tags=["recommendations"])


@router.get("", response_model=list[RecommendationOut])
def get_recommendations(user_id: str, course_id: str, top_k: int = 5, store=Depends(get_store)):
    settings = get_settings()
    now = datetime.now(timezone.utc)
    inputs = []
    for concept_id, meta in store.concepts.items():
        if meta["course_id"] != course_id:
            continue
        state = store.get_or_create_state(user_id, concept_id)
        importance = graph_importance(store.graph, concept_id)
        ur = compute_uncertainty(state, graph_importance=importance, now=now,
                                  half_life_days=settings.RECENCY_HALF_LIFE_DAYS)
        inputs.append(RecommendationInput(
            concept_id=concept_id, mastery=state.mastery,
            confidence=confidence_from_uncertainty(ur.uncertainty), uncertainty=ur.uncertainty,
            importance=importance, evidence_quality=1.0 - ur.components["quality"],
        ))
    ranked = compute_recommendations(inputs, top_k=top_k)
    return [RecommendationOut(**r.to_dict()) for r in ranked]
