"""GET /probes/next, POST /probes/{id}/submit -- the active-probing + self-correction loop."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import get_embedder, get_llm, get_store
from app.core.config import get_settings
from app.core.logging import get_logger, log_event
from app.graph.graph_algorithms import graph_importance, propagate_evidence_effect
from app.ml.learner_model import EvidenceEvent, EvidenceType
from app.ml.uncertainty import compute_uncertainty, confidence_from_uncertainty
from app.probing.probe_engine import ProbeCandidate, default_relevance, select_next_probe
from app.recommendation.recommendation_engine import RecommendationInput, compute_recommendations
from app.schemas.api_schemas import ConceptStateOut, ProbeOut, ProbeSubmitIn, ProbeSubmitOut
from app.retrieval.embeddings import EmbeddingService
from app.services.probe_generation_service import GeneratedProbe, evaluate_response, generate_probe

router = APIRouter(prefix="/probes", tags=["probes"])
logger = get_logger("probes")


def _state_to_schema(store, user_id: str, concept_id: str, half_life: float) -> ConceptStateOut:
    state = store.get_or_create_state(user_id, concept_id)
    ur = compute_uncertainty(state, graph_importance=graph_importance(store.graph, concept_id),
                              now=datetime.now(timezone.utc), half_life_days=half_life)
    return ConceptStateOut(
        concept_id=concept_id, mastery=state.mastery, confidence=confidence_from_uncertainty(ur.uncertainty),
        uncertainty=ur.uncertainty, reasons=ur.reasons, alpha=state.alpha, beta=state.beta,
        evidence_count=state.evidence_count, last_validated_at=state.last_validated_at,
    )


@router.get("/next", response_model=ProbeOut)
def get_next_probe(
    user_id: str,
    course_id: str,
    concept_id: str | None = None,
    store=Depends(get_store),
    llm=Depends(get_llm),
    embedder: EmbeddingService = Depends(get_embedder),
):
    settings = get_settings()
    now = datetime.now(timezone.utc)

    course_concepts = [
        (concept_id, meta) for concept_id, meta in store.concepts.items() if meta["course_id"] == course_id
    ]
    uncertainty_by_concept = {}
    rec_inputs = []
    for concept_id, _meta in course_concepts:
        state = store.get_or_create_state(user_id, concept_id)
        importance = graph_importance(store.graph, concept_id)
        ur = compute_uncertainty(state, graph_importance=importance, now=now, half_life_days=settings.RECENCY_HALF_LIFE_DAYS)
        uncertainty_by_concept[concept_id] = (state, importance, ur)
        rec_inputs.append(RecommendationInput(
            concept_id=concept_id, mastery=state.mastery,
            confidence=confidence_from_uncertainty(ur.uncertainty), uncertainty=ur.uncertainty,
            importance=importance, evidence_quality=1.0 - ur.components["quality"],
        ))
    # No dedicated study-goals feature yet, so the recommendation engine's own
    # top-priority concepts double as a proxy "active goal" -- this is what the
    # app already told the learner to focus on, so probing should weight it too.
    active_goal_concepts = {r.concept_id for r in compute_recommendations(rec_inputs, top_k=3)}

    candidates = []
    for concept_id, state_importance_ur in uncertainty_by_concept.items():
        state, importance, ur = state_importance_ur
        relevance = default_relevance(concept_id, active_goal_concepts=active_goal_concepts,
                                       last_interacted_at=state.last_validated_at, now=now)
        candidates.append(ProbeCandidate(concept_id=concept_id, uncertainty=ur.uncertainty,
                                          importance=importance, relevance=relevance, reasons=ur.reasons))

    if concept_id is not None:
        # An explicit learner choice (e.g. "probe this concept" from the
        # dashboard/graph) overrides the deterministic selector -- that's the
        # human choosing, not the algorithm being second-guessed by the LLM.
        chosen = next((c for c in candidates if c.concept_id == concept_id), None)
        if chosen is None:
            raise HTTPException(status_code=404, detail=f"Concept '{concept_id}' not found in course '{course_id}'")
    else:
        chosen = select_next_probe(candidates)  # deterministic selection -- never delegated to the LLM
        if chosen is None:
            raise HTTPException(status_code=404, detail="No concepts available to probe for this course")

    # Ground the generated question in real retrieved source material: embed the
    # concept name/description and pull the most relevant chunks from FAISS.
    concept_name = store.concepts[chosen.concept_id]["name"]
    query_embedding = embedder.encode(concept_name)
    retrieved = store.vector_store.search(query_embedding, top_k=3)
    source_chunks = [{"text": r.text, "chunk_id": r.chunk_id} for r in retrieved]
    if not source_chunks:
        # No ingested material yet for this concept -- fall back to a generic
        # recall-style prompt rather than failing the whole probe-selection request.
        source_chunks = [{"text": concept_name, "chunk_id": None}]
    generated = generate_probe(chosen.concept_id, source_chunks, llm)
    if generated is None:
        generated = GeneratedProbe(
            concept_id=chosen.concept_id,
            question=f"In your own words, explain the concept: {store.concepts[chosen.concept_id]['name']}",
            options=None, answer_key=store.concepts[chosen.concept_id]["name"], difficulty=0.5, source_chunk_ids=[],
        )

    probe_id = str(uuid.uuid4())
    store.add_assessment_item(probe_id, generated.__dict__ | {"probe_score": chosen.score, "created_at": now.isoformat()})
    log_event(logger, "probe_selected", concept_id=chosen.concept_id, probe_score=chosen.score, reasons=chosen.reasons)

    return ProbeOut(probe_id=probe_id, concept_id=chosen.concept_id, question=generated.question,
                     options=generated.options, difficulty=generated.difficulty,
                     probe_score=chosen.score, reasons=chosen.reasons)


@router.post("/{probe_id}/submit", response_model=ProbeSubmitOut)
def submit_probe(probe_id: str, payload: ProbeSubmitIn, store=Depends(get_store)):
    settings = get_settings()
    record = store.assessment_items.get(probe_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Unknown probe '{probe_id}'")

    probe = GeneratedProbe(
        concept_id=record["concept_id"], question=record["question"], options=record["options"],
        answer_key=record["answer_key"], difficulty=record["difficulty"], source_chunk_ids=record["source_chunk_ids"],
    )
    before = _state_to_schema(store, payload.user_id, probe.concept_id, settings.RECENCY_HALF_LIFE_DAYS)

    correct = evaluate_response(probe, payload.response)
    store.record_evidence(payload.user_id, probe.concept_id,
                           EvidenceEvent(evidence_type=EvidenceType.PERFORMANCE, correct=correct, source_id=probe_id))

    after = _state_to_schema(store, payload.user_id, probe.concept_id, settings.RECENCY_HALF_LIFE_DAYS)

    effects = propagate_evidence_effect(store.graph, probe.concept_id, max_hops=2)
    log_event(logger, "probe_submitted", probe_id=probe_id, correct=correct,
              before_mastery=before.mastery, after_mastery=after.mastery)

    return ProbeSubmitOut(
        correct=correct, before=before, after=after,
        propagated_effects=[{"concept_id": e.concept_id, "relation_path": e.relation_path, "weight": e.decay_applied} for e in effects],
    )
