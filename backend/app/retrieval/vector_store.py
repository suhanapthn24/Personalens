"""
Vector memory service.

FAISSVectorStore is the production implementation (persists a FAISS index
+ metadata mapping to disk, per section 33 of the spec). NumpyVectorStore
is a dependency-free fallback with an IDENTICAL interface, used when the
`faiss` package isn't installed (e.g. this offline dev sandbox) so the
retrieval logic itself can still be exercised and unit-tested. Application
code depends only on the VectorStore interface, never on FAISS directly,
so switching is a one-line change (get_vector_store() below).
"""
from __future__ import annotations

import json
import os
from abc import ABC, abstractmethod
from dataclasses import dataclass

import numpy as np


@dataclass
class RetrievedChunk:
    chunk_id: str
    doc_id: str
    text: str
    score: float
    source_type: str
    page_or_slide: int | None


class VectorStore(ABC):
    @abstractmethod
    def add(self, chunk_id: str, embedding: np.ndarray, metadata: dict) -> None: ...

    @abstractmethod
    def search(self, query_embedding: np.ndarray, top_k: int = 5) -> list[RetrievedChunk]: ...

    @abstractmethod
    def persist(self) -> None: ...

    @abstractmethod
    def load(self) -> None: ...

    @abstractmethod
    def __len__(self) -> int: ...


class NumpyVectorStore(VectorStore):
    """
    Brute-force cosine-similarity search over an in-memory numpy matrix,
    persisted as .npy + a metadata JSON sidecar. Adequate for the MVP data
    scale described in the spec (single course, hundreds of chunks) and
    exactly reproduces the metadata-preserving, provenance-returning
    contract required of the FAISS-backed store, without the external
    dependency -- making it a genuine (not mocked) fallback.
    """

    def __init__(self, data_dir: str):
        self.data_dir = data_dir
        os.makedirs(data_dir, exist_ok=True)
        self._vectors: list[np.ndarray] = []
        self._metadata: list[dict] = []

    def add(self, chunk_id: str, embedding: np.ndarray, metadata: dict) -> None:
        vec = np.asarray(embedding, dtype=np.float32)
        norm = np.linalg.norm(vec)
        if norm > 0:
            vec = vec / norm
        self._vectors.append(vec)
        meta = dict(metadata)
        meta["chunk_id"] = chunk_id
        self._metadata.append(meta)

    def search(self, query_embedding: np.ndarray, top_k: int = 5) -> list[RetrievedChunk]:
        if not self._vectors:
            return []
        query = np.asarray(query_embedding, dtype=np.float32)
        qnorm = np.linalg.norm(query)
        if qnorm > 0:
            query = query / qnorm
        matrix = np.vstack(self._vectors)
        scores = matrix @ query  # cosine similarity, since both sides are unit-normalised
        top_indices = np.argsort(-scores)[:top_k]

        results = []
        for idx in top_indices:
            meta = self._metadata[idx]
            results.append(
                RetrievedChunk(
                    chunk_id=meta["chunk_id"],
                    doc_id=meta.get("doc_id", ""),
                    text=meta.get("text", ""),
                    score=float(scores[idx]),
                    source_type=meta.get("source_type", ""),
                    page_or_slide=meta.get("page_or_slide"),
                )
            )
        return results

    def persist(self) -> None:
        if self._vectors:
            np.save(os.path.join(self.data_dir, "vectors.npy"), np.vstack(self._vectors))
        with open(os.path.join(self.data_dir, "metadata.json"), "w") as f:
            json.dump(self._metadata, f)

    def load(self) -> None:
        vec_path = os.path.join(self.data_dir, "vectors.npy")
        meta_path = os.path.join(self.data_dir, "metadata.json")
        if os.path.exists(vec_path) and os.path.exists(meta_path):
            matrix = np.load(vec_path)
            self._vectors = [matrix[i] for i in range(matrix.shape[0])]
            with open(meta_path) as f:
                self._metadata = json.load(f)

    def __len__(self) -> int:
        return len(self._vectors)


class FAISSVectorStore(VectorStore):
    """Production vector store backed by FAISS (IndexFlatIP over normalised vectors == cosine similarity)."""

    def __init__(self, data_dir: str, dim: int):
        try:
            import faiss  # noqa: F401
        except ImportError as exc:
            raise ImportError(
                "faiss is not installed. Run `pip install faiss-cpu` (see backend/requirements.txt), "
                "or use NumpyVectorStore for local development."
            ) from exc
        import faiss

        self._faiss = faiss
        self.data_dir = data_dir
        os.makedirs(data_dir, exist_ok=True)
        self.dim = dim
        self.index = faiss.IndexFlatIP(dim)
        self._metadata: list[dict] = []

    def add(self, chunk_id: str, embedding: np.ndarray, metadata: dict) -> None:
        vec = np.asarray(embedding, dtype=np.float32).reshape(1, -1)
        self._faiss.normalize_L2(vec)
        self.index.add(vec)
        meta = dict(metadata)
        meta["chunk_id"] = chunk_id
        self._metadata.append(meta)

    def search(self, query_embedding: np.ndarray, top_k: int = 5) -> list[RetrievedChunk]:
        if self.index.ntotal == 0:
            return []
        query = np.asarray(query_embedding, dtype=np.float32).reshape(1, -1)
        self._faiss.normalize_L2(query)
        scores, indices = self.index.search(query, min(top_k, self.index.ntotal))
        results = []
        for score, idx in zip(scores[0], indices[0]):
            if idx < 0:
                continue
            meta = self._metadata[idx]
            results.append(
                RetrievedChunk(
                    chunk_id=meta["chunk_id"], doc_id=meta.get("doc_id", ""),
                    text=meta.get("text", ""), score=float(score),
                    source_type=meta.get("source_type", ""), page_or_slide=meta.get("page_or_slide"),
                )
            )
        return results

    def persist(self) -> None:
        self._faiss.write_index(self.index, os.path.join(self.data_dir, "index.faiss"))
        with open(os.path.join(self.data_dir, "metadata.json"), "w") as f:
            json.dump(self._metadata, f)

    def load(self) -> None:
        index_path = os.path.join(self.data_dir, "index.faiss")
        meta_path = os.path.join(self.data_dir, "metadata.json")
        if os.path.exists(index_path):
            self.index = self._faiss.read_index(index_path)
        if os.path.exists(meta_path):
            with open(meta_path) as f:
                self._metadata = json.load(f)

    def __len__(self) -> int:
        return self.index.ntotal


def get_vector_store(data_dir: str, dim: int = 384) -> VectorStore:
    """Prefer FAISS when available; fall back to the numpy store otherwise. Same interface either way."""
    try:
        store: VectorStore = FAISSVectorStore(data_dir=data_dir, dim=dim)
    except ImportError:
        store = NumpyVectorStore(data_dir=data_dir)
    store.load()
    return store
