"""POST /documents/upload -- section 30 of the spec."""
from __future__ import annotations

import os
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from app.api.deps import get_embedder, get_llm, get_store
from app.core.config import get_settings
from app.core.logging import get_logger, log_event
from app.ingestion.chunking import chunk_text
from app.ingestion.concept_extraction import extract_concepts_from_chunk, normalize_concept_name
from app.ingestion.processors import DocumentProcessingError, UnsupportedFileError, extract_document
from app.retrieval.embeddings import EmbeddingService
from app.schemas.api_schemas import DocumentOut, DocumentUploadResponse

router = APIRouter(prefix="/documents", tags=["documents"])
logger = get_logger("documents")


@router.get("", response_model=list[DocumentOut])
def list_documents(course_id: str, store=Depends(get_store)):
    docs = [
        DocumentOut(
            document_id=doc_id, filename=meta["filename"], status=meta["status"],
            chunk_count=meta["chunk_count"], uploaded_at=meta.get("uploaded_at"),
        )
        for doc_id, meta in store.documents.items()
        if meta.get("course_id") == course_id
    ]
    return sorted(docs, key=lambda d: d.uploaded_at or "", reverse=True)


@router.post("/upload", response_model=DocumentUploadResponse)
async def upload_document(
    course_id: str,
    user_id: str,
    file: UploadFile = File(...),
    store=Depends(get_store),
    llm=Depends(get_llm),
    embedder: EmbeddingService = Depends(get_embedder),
):
    settings = get_settings()
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)

    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in {".pdf", ".pptx", ".docx", ".txt", ".md"}:
        raise HTTPException(status_code=400, detail=f"Unsupported file type '{ext}'")

    document_id = str(uuid.uuid4())
    saved_path = os.path.join(settings.UPLOAD_DIR, f"{document_id}{ext}")
    contents = await file.read()
    if len(contents) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")
    if len(contents) > settings.MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(status_code=400, detail=f"File exceeds {settings.MAX_UPLOAD_MB}MB limit")

    with open(saved_path, "wb") as f:
        f.write(contents)

    log_event(logger, "document_upload", document_id=document_id, filename=file.filename)

    try:
        pages = extract_document(saved_path, max_file_size_mb=settings.MAX_UPLOAD_MB)
    except (DocumentProcessingError, UnsupportedFileError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    source_type = ext.lstrip(".")
    all_chunks = []
    for page in pages:
        chunks = chunk_text(page.text, doc_id=document_id, user_id=user_id, source_type=source_type,
                             page_or_slide=page.page_or_slide)
        all_chunks.extend(chunks)

    concept_names_seen: set[str] = set()
    for chunk in all_chunks:
        embedding = embedder.encode(chunk.text)
        store.vector_store.add(chunk.chunk_id, embedding, {
            "doc_id": chunk.doc_id, "text": chunk.text,
            "source_type": chunk.source_type, "page_or_slide": chunk.page_or_slide,
        })
        concepts, relations = extract_concepts_from_chunk(chunk, llm)
        for c in concepts:
            store.add_concept(c.normalized_name, c.name, course_id, user_id)
            concept_names_seen.add(c.normalized_name)
        for r in relations:
            store.add_relation(normalize_concept_name(r.source), r.relation, normalize_concept_name(r.target))

    store.vector_store.persist()
    store.add_document(document_id, file.filename or "", "processed", len(all_chunks), course_id, user_id)

    log_event(logger, "ingestion_complete", document_id=document_id, chunks=len(all_chunks), concepts=len(concept_names_seen))

    return DocumentUploadResponse(
        document_id=document_id, filename=file.filename or "", status="processed",
        chunk_count=len(all_chunks), concept_count=len(concept_names_seen),
    )
