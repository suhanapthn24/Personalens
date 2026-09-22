"""
Text cleaning + chunking with provenance tracking.

Every chunk carries enough metadata to answer "where did this knowledge
come from", per section 6 of the spec.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass
class Chunk:
    chunk_id: str
    doc_id: str
    user_id: str
    text: str
    uploaded_at: datetime
    source_type: str          # "pdf" | "pptx" | "docx" | "txt"
    page_or_slide: int | None = None

    def to_dict(self) -> dict:
        return {
            "chunk_id": self.chunk_id,
            "doc_id": self.doc_id,
            "user_id": self.user_id,
            "text": self.text,
            "uploaded_at": self.uploaded_at.isoformat(),
            "source_type": self.source_type,
            "page_or_slide": self.page_or_slide,
        }


def clean_text(raw: str) -> str:
    """Collapse whitespace, drop control characters, strip. Deliberately conservative --
    we do not want to destroy meaningful structure (e.g. bullet markers) that later
    helps concept extraction."""
    text = raw.replace("\x00", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def chunk_text(
    text: str,
    doc_id: str,
    user_id: str,
    source_type: str,
    page_or_slide: int | None = None,
    max_chars: int = 1200,
    overlap_chars: int = 150,
) -> list[Chunk]:
    """
    Simple sentence-boundary-aware sliding window chunker. Splits on
    paragraph/sentence boundaries where possible so chunks stay
    semantically coherent for embedding, with a small overlap so a concept
    mentioned right at a chunk boundary isn't lost from either chunk.
    """
    text = clean_text(text)
    if not text:
        return []

    # Split into sentence-ish units first, then greedily pack into windows.
    units = re.split(r"(?<=[.!?])\s+|\n{2,}", text)
    units = [u.strip() for u in units if u.strip()]

    chunks: list[Chunk] = []
    current = ""
    now = datetime.now(timezone.utc)

    def flush(buf: str) -> None:
        if not buf.strip():
            return
        digest = hashlib.sha256(f"{doc_id}:{len(chunks)}:{buf[:50]}".encode()).hexdigest()[:16]
        chunks.append(
            Chunk(
                chunk_id=f"chunk_{digest}",
                doc_id=doc_id,
                user_id=user_id,
                text=buf.strip(),
                uploaded_at=now,
                source_type=source_type,
                page_or_slide=page_or_slide,
            )
        )

    for unit in units:
        if len(current) + len(unit) + 1 <= max_chars:
            current = f"{current} {unit}".strip()
        else:
            flush(current)
            # start next window with overlap from the tail of the previous chunk
            tail = current[-overlap_chars:] if len(current) > overlap_chars else current
            current = f"{tail} {unit}".strip()
    flush(current)

    return chunks
