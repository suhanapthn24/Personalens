"""
Embedding generation service.

Production path uses sentence-transformers/all-MiniLM-L6-v2 (384-dim),
per section 8 of the spec. A deterministic hashing-based fallback is
provided so the retrieval pipeline can be developed/tested without
downloading a model or having network access -- it is NOT semantically
meaningful and must never be used outside local dev/tests (enforced by
requiring an explicit allow_fallback=True).
"""
from __future__ import annotations

import hashlib

import numpy as np

EMBEDDING_DIM = 384


class EmbeddingService:
    """
    Loading sentence-transformers + the model is expensive (~15s: torch
    import plus model weights), so it happens lazily on first encode()
    call rather than in __init__ -- constructing this service (e.g. at
    app startup) must not pay that cost, especially since `uvicorn
    --reload` reconstructs the whole process on every file save.
    """

    def __init__(self, model_name: str = "all-MiniLM-L6-v2", allow_fallback: bool = False):
        self.model_name = model_name
        self._model = None
        self._model_loaded = False
        self._allow_fallback = allow_fallback

    def _ensure_model(self) -> None:
        if self._model_loaded:
            return
        self._model_loaded = True
        try:
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(self.model_name)
        except ImportError:
            if not self._allow_fallback:
                raise ImportError(
                    "sentence-transformers is not installed. Run "
                    "`pip install sentence-transformers` (see backend/requirements.txt), "
                    "or construct EmbeddingService(allow_fallback=True) for local dev only."
                )

    def encode(self, text: str) -> np.ndarray:
        self._ensure_model()
        if self._model is not None:
            return np.asarray(self._model.encode(text), dtype=np.float32)
        return self._hashing_fallback(text)

    def encode_batch(self, texts: list[str]) -> list[np.ndarray]:
        self._ensure_model()
        if self._model is not None:
            return [np.asarray(v, dtype=np.float32) for v in self._model.encode(texts)]
        return [self._hashing_fallback(t) for t in texts]

    @staticmethod
    def _hashing_fallback(text: str, dim: int = EMBEDDING_DIM) -> np.ndarray:
        """
        Deterministic pseudo-embedding: hashes overlapping word shingles
        into a fixed-size vector. Two texts sharing more vocabulary will
        have (weakly) higher cosine similarity than unrelated texts, which
        is enough to exercise top-k retrieval logic in tests, but this is
        NOT a substitute for real sentence embeddings in production.
        """
        vec = np.zeros(dim, dtype=np.float32)
        words = text.lower().split()
        for w in words:
            h = int(hashlib.sha256(w.encode()).hexdigest(), 16)
            idx = h % dim
            sign = 1.0 if (h // dim) % 2 == 0 else -1.0
            vec[idx] += sign
        norm = np.linalg.norm(vec)
        return vec / norm if norm > 0 else vec
