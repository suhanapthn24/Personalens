"""POST /chat -- grounded conversational interface (section 23)."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends

from app.api.deps import get_embedder, get_llm, get_store
from app.core.config import get_settings
from app.graph.graph_algorithms import graph_importance
from app.ml.uncertainty import compute_uncertainty, confidence_from_uncertainty
from app.recommendation.recommendation_engine import RecommendationInput, compute_recommendations
from app.retrieval.embeddings import EmbeddingService
from app.schemas.api_schemas import ChatIn, ChatOut
from app.services.chat_service import ChatContext, answer_chat

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("", response_model=ChatOut)
def chat(payload: ChatIn, store=Depends(get_store), llm=Depends(get_llm), embedder: EmbeddingService = Depends(get_embedder)):
    settings = get_settings()
    now = datetime.now(timezone.utc)

    learner_states = []
    rec_inputs = []
    for concept_id, meta in store.concepts.items():
        state = store.get_or_create_state(payload.user_id, concept_id)
        importance = graph_importance(store.graph, concept_id)
        ur = compute_uncertainty(state, graph_importance=importance, now=now,
                                  half_life_days=settings.RECENCY_HALF_LIFE_DAYS)
        learner_states.append({
            "concept_id": concept_id, "mastery": state.mastery,
            "confidence": confidence_from_uncertainty(ur.uncertainty),
            "uncertainty": ur.uncertainty, "reasons": ur.reasons,
        })
        rec_inputs.append(RecommendationInput(
            concept_id=concept_id, mastery=state.mastery,
            confidence=confidence_from_uncertainty(ur.uncertainty), uncertainty=ur.uncertainty,
            importance=importance, evidence_quality=1.0 - ur.components["quality"],
        ))

    recommendations = [r.to_dict() for r in compute_recommendations(rec_inputs, top_k=3)]

    query_embedding = embedder.encode(payload.message)
    retrieved = store.vector_store.search(query_embedding, top_k=6)
    retrieved_chunks = [
        {
            "doc_id": r.doc_id, "text": r.text, "score": r.score,
            "page_or_slide": r.page_or_slide,
            "filename": store.documents.get(r.doc_id, {}).get("filename", r.doc_id),
        }
        for r in retrieved
    ]

    context = ChatContext(learner_states=learner_states, recommendations=recommendations, retrieved_chunks=retrieved_chunks)
    response_text = answer_chat(payload.message, context, llm)

    return ChatOut(response=response_text, grounded_on={
        "learner_states": learner_states, "recommendations": recommendations,
        "retrieved_chunk_count": len(retrieved_chunks),
        "sources": [
            {"filename": c["filename"], "page_or_slide": c["page_or_slide"], "snippet": c["text"][:240]}
            for c in retrieved_chunks
        ],
    })
