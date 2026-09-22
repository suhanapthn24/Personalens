"""Shared FastAPI dependencies: one process-wide store + LLM provider + vector store for the MVP."""
from __future__ import annotations

from app.core.config import get_settings
from app.core.logging import get_logger
from app.llm.base import LLMProvider
from app.llm.factory import get_llm_provider
from app.repositories.in_memory_store import InMemoryStore
from app.retrieval.embeddings import EmbeddingService
from app.retrieval.vector_store import get_vector_store

logger = get_logger("deps")
_settings = get_settings()


def _build_store() -> InMemoryStore:
    """
    Prefer a Postgres+Neo4j-backed store so learner state survives a backend
    restart. If either database is unreachable, degrade to the pure
    in-memory store rather than failing to boot -- same philosophy as the
    LLMError handler in app/main.py.
    """
    vector_store = get_vector_store(_settings.FAISS_DATA_DIR, dim=_settings.EMBEDDING_DIM)
    try:
        from app.repositories.postgres_store import PersistentStore
        return PersistentStore(
            vector_store=vector_store, neo4j_uri=_settings.NEO4J_URI,
            neo4j_user=_settings.NEO4J_USER, neo4j_password=_settings.NEO4J_PASSWORD,
        )
    except Exception as exc:
        logger.warning(f"Falling back to in-memory store (data will not survive a restart): {exc}")
        return InMemoryStore(vector_store=vector_store)


_store = _build_store()
_llm: LLMProvider = get_llm_provider()
# Shared across chat/documents/probes routes -- constructing this loads a real
# SentenceTransformer model, which is expensive enough (~9s) that each route
# must not create its own copy.
_embedder = EmbeddingService(allow_fallback=True)  # production: allow_fallback=False, requires sentence-transformers


def get_store() -> InMemoryStore:
    return _store


def get_llm() -> LLMProvider:
    return _llm


def get_embedder() -> EmbeddingService:
    return _embedder
