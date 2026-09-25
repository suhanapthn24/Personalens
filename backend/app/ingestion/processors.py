"""
Document processors for PDF, PPTX, DOCX, TXT.

Each processor exposes extract_text(path) -> list[(text, page_or_slide)]
so the caller (ingestion service) can chunk each page/slide independently
and keep accurate provenance. Optional dependencies (PyMuPDF) are imported
lazily so the rest of the application can run without them installed; a
missing dependency raises a clear, actionable error rather than an opaque
ImportError deep in a call stack.
"""
from __future__ import annotations

import os
import re
import unicodedata
from dataclasses import dataclass


class UnsupportedFileError(Exception):
    pass


class DocumentProcessingError(Exception):
    pass


@dataclass
class ExtractedPage:
    text: str
    page_or_slide: int


# Custom bullet/icon glyphs in slide/PDF fonts (e.g. Wingdings) commonly have
# no real Unicode mapping, so text extractors emit lone surrogates or private-
# use-area codepoints for them. Left in place, this garbage gets embedded and
# sent to the LLM as "course material", degrading both retrieval and answers.
# Nothing meaningful is lost by dropping it -- it was never a real character.
_UNMAPPED_GLYPH_RE = re.compile("[\ud800-\udfff-]")


def _clean_extracted_text(text: str) -> str:
    text = _UNMAPPED_GLYPH_RE.sub(" ", text)
    text = "".join(ch for ch in text if ch in "\n\t" or unicodedata.category(ch)[0] != "C")
    return re.sub(r"[ \t]+", " ", text)


def extract_pdf(path: str) -> list[ExtractedPage]:
    try:
        import fitz  # PyMuPDF
    except ImportError as exc:
        raise DocumentProcessingError(
            "PyMuPDF is not installed. Run `pip install pymupdf` (see backend/requirements.txt)."
        ) from exc
    try:
        doc = fitz.open(path)
    except Exception as exc:  # malformed PDF
        raise DocumentProcessingError(f"Could not open PDF '{path}': {exc}") from exc

    pages: list[ExtractedPage] = []
    try:
        for i, page in enumerate(doc, start=1):
            text = page.get_text("text") or ""
            if text.strip():
                pages.append(ExtractedPage(text=text, page_or_slide=i))
    finally:
        doc.close()

    if not pages:
        raise DocumentProcessingError(f"PDF '{path}' contained no extractable text (possibly scanned/image-only).")
    return pages


def extract_pptx(path: str) -> list[ExtractedPage]:
    try:
        from pptx import Presentation
    except ImportError as exc:
        raise DocumentProcessingError("python-pptx is not installed.") from exc
    try:
        prs = Presentation(path)
    except Exception as exc:
        raise DocumentProcessingError(f"Could not open PPTX '{path}': {exc}") from exc

    pages: list[ExtractedPage] = []
    for i, slide in enumerate(prs.slides, start=1):
        texts = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                for para in shape.text_frame.paragraphs:
                    t = "".join(run.text for run in para.runs)
                    if t.strip():
                        texts.append(t)
            if shape.has_table:
                for row in shape.table.rows:
                    for cell in row.cells:
                        if cell.text.strip():
                            texts.append(cell.text)
        joined = "\n".join(texts)
        if joined.strip():
            pages.append(ExtractedPage(text=joined, page_or_slide=i))

    if not pages:
        raise DocumentProcessingError(f"PPTX '{path}' contained no extractable text.")
    return pages


def extract_docx(path: str) -> list[ExtractedPage]:
    try:
        import docx
    except ImportError as exc:
        raise DocumentProcessingError("python-docx is not installed.") from exc
    try:
        document = docx.Document(path)
    except Exception as exc:
        raise DocumentProcessingError(f"Could not open DOCX '{path}': {exc}") from exc

    paragraphs = [p.text for p in document.paragraphs if p.text.strip()]
    for table in document.tables:
        for row in table.rows:
            for cell in row.cells:
                if cell.text.strip():
                    paragraphs.append(cell.text)

    full_text = "\n".join(paragraphs)
    if not full_text.strip():
        raise DocumentProcessingError(f"DOCX '{path}' contained no extractable text.")
    # DOCX has no native page concept at the text-extraction layer; treat the whole
    # document as a single logical unit (page_or_slide=None handled by caller).
    return [ExtractedPage(text=full_text, page_or_slide=1)]


def extract_txt(path: str) -> list[ExtractedPage]:
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()
    except OSError as exc:
        raise DocumentProcessingError(f"Could not read TXT '{path}': {exc}") from exc
    if not content.strip():
        raise DocumentProcessingError(f"TXT file '{path}' is empty.")
    return [ExtractedPage(text=content, page_or_slide=1)]


EXTRACTORS = {
    ".pdf": extract_pdf,
    ".pptx": extract_pptx,
    ".docx": extract_docx,
    ".txt": extract_txt,
    ".md": extract_txt,
}


def extract_document(path: str, max_file_size_mb: float = 50.0) -> list[ExtractedPage]:
    """Dispatch to the correct extractor based on file extension, with validation."""
    if not os.path.exists(path):
        raise DocumentProcessingError(f"File not found: {path}")

    size_mb = os.path.getsize(path) / (1024 * 1024)
    if size_mb == 0:
        raise DocumentProcessingError(f"File '{path}' is empty (0 bytes).")
    if size_mb > max_file_size_mb:
        raise DocumentProcessingError(
            f"File '{path}' is {size_mb:.1f}MB, exceeding the {max_file_size_mb}MB limit."
        )

    ext = os.path.splitext(path)[1].lower()
    extractor = EXTRACTORS.get(ext)
    if extractor is None:
        raise UnsupportedFileError(
            f"Unsupported file type '{ext}'. Supported: {sorted(EXTRACTORS.keys())}"
        )
    pages = extractor(path)
    return [ExtractedPage(text=_clean_extracted_text(p.text), page_or_slide=p.page_or_slide) for p in pages]
