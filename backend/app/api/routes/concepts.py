"""GET /courses/{id}/concepts, GET /concepts/{id}/state, GET /concepts/{id}/graph"""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import get_store
from app.core.config import get_settings
from app.graph.graph_algorithms import graph_importance
from app.ml.uncertainty import compute_uncertainty, confidence_from_uncertainty
from app.schemas.api_schemas import (
    ConceptOut,
    ConceptStateOut,
    CourseGraphEdgeOut,
    CourseGraphNodeOut,
    CourseGraphOut,
    GraphNeighbourhoodOut,
)

router = APIRouter(tags=["concepts"])


@router.get("/courses/{course_id}/graph", response_model=CourseGraphOut)
def get_course_graph(course_id: str, user_id: str, store=Depends(get_store)):
    settings = get_settings()
    now = datetime.now(timezone.utc)
    course_concept_ids = {concept_id for concept_id, meta in store.concepts.items() if meta["course_id"] == course_id}

    nodes = []
    for concept_id in course_concept_ids:
        meta = store.concepts[concept_id]
        state = store.get_or_create_state(user_id, concept_id)
        importance = graph_importance(store.graph, concept_id)
        ur = compute_uncertainty(state, graph_importance=importance, now=now, half_life_days=settings.RECENCY_HALF_LIFE_DAYS)
        nodes.append(CourseGraphNodeOut(
            id=concept_id, name=meta["name"], mastery=state.mastery,
            confidence=confidence_from_uncertainty(ur.uncertainty), uncertainty=ur.uncertainty,
            importance=importance,
        ))

    edges = [
        CourseGraphEdgeOut(source=source, target=target, relation=relation)
        for relation, adjacency in store.graph.edges.items()
        for source, targets in adjacency.items()
        if source in course_concept_ids
        for target in targets
        if target in course_concept_ids
    ]
    return CourseGraphOut(nodes=nodes, edges=edges)


@router.get("/courses/{course_id}/concepts", response_model=list[ConceptOut])
def list_concepts(course_id: str, user_id: str, store=Depends(get_store)):
    settings = get_settings()
    results = []
    for concept_id, meta in store.concepts.items():
        if meta["course_id"] != course_id:
            continue
        state = store.get_or_create_state(user_id, concept_id)
        importance = graph_importance(store.graph, concept_id)
        ur = compute_uncertainty(state, graph_importance=importance, now=datetime.now(timezone.utc),
                                  half_life_days=settings.RECENCY_HALF_LIFE_DAYS)
        results.append(ConceptOut(
            id=concept_id, name=meta["name"], mastery=state.mastery,
            confidence=confidence_from_uncertainty(ur.uncertainty), uncertainty=ur.uncertainty,
            evidence_count=state.evidence_count, last_validated_at=state.last_validated_at,
        ))
    return results


@router.get("/concepts/{concept_id}/state", response_model=ConceptStateOut)
def get_concept_state(concept_id: str, user_id: str, store=Depends(get_store)):
    if concept_id not in store.concepts:
        raise HTTPException(status_code=404, detail=f"Unknown concept '{concept_id}'")
    settings = get_settings()
    state = store.get_or_create_state(user_id, concept_id)
    importance = graph_importance(store.graph, concept_id)
    ur = compute_uncertainty(state, graph_importance=importance, now=datetime.now(timezone.utc),
                              half_life_days=settings.RECENCY_HALF_LIFE_DAYS)
    return ConceptStateOut(
        concept_id=concept_id, mastery=state.mastery, confidence=confidence_from_uncertainty(ur.uncertainty),
        uncertainty=ur.uncertainty, reasons=ur.reasons, alpha=state.alpha, beta=state.beta,
        evidence_count=state.evidence_count, last_validated_at=state.last_validated_at,
    )


@router.get("/concepts/{concept_id}/graph", response_model=GraphNeighbourhoodOut)
def get_concept_graph(concept_id: str, store=Depends(get_store)):
    if concept_id not in store.graph.nodes:
        raise HTTPException(status_code=404, detail=f"Unknown concept '{concept_id}'")
    neighbours = store.graph.direct_neighbours(concept_id)
    return GraphNeighbourhoodOut(
        concept_id=concept_id,
        prerequisites=sorted(store.graph.upstream_of(concept_id)),
        downstream=sorted(store.graph.downstream_of(concept_id)),
        importance=graph_importance(store.graph, concept_id),
    )
