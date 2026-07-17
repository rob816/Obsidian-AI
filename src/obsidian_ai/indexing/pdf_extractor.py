"""Digital-PDF text extraction -> Chunk objects tagged source_type="pdf".

Only handles PDFs with a real embedded text layer. Scanned PDFs (no extractable text
on any page) raise ScannedPdfError so the caller can skip/log them rather than index
nothing under a misleading "success". No OCR - that's an explicit non-goal for v1
(see the plan's Risks section).
"""

from __future__ import annotations

from pathlib import Path

import pymupdf

from obsidian_ai.models.chunk import Chunk


class ScannedPdfError(ValueError):
    """Raised when a PDF has no extractable text on any page (likely scanned)."""


def extract_chunks(pdf_path: Path) -> list[Chunk]:
    doc = pymupdf.open(pdf_path)
    try:
        pages_text = [page.get_text().strip() for page in doc]
    finally:
        doc.close()

    if not any(pages_text):
        raise ScannedPdfError(f"{pdf_path} has no extractable text on any page (likely scanned)")

    return [
        Chunk(text=text, heading_trail=[f"Page {i + 1}"], links=[])
        for i, text in enumerate(pages_text)
        if text
    ]
