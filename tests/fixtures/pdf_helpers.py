"""Helpers for generating throwaway PDF fixtures on the fly (no binary files in git)."""

from __future__ import annotations

from pathlib import Path

import pymupdf


def make_digital_pdf(path: Path, pages_text: list[str]) -> None:
    """A PDF with a real embedded text layer, one page per string in pages_text."""
    doc = pymupdf.open()
    for text in pages_text:
        page = doc.new_page()
        page.insert_text((72, 72), text)
    doc.save(path)
    doc.close()


def make_scanned_pdf(path: Path, num_pages: int = 1) -> None:
    """A PDF with no text layer at all - an image-only page, as a real scanned PDF
    (with no OCR text layer) would produce."""
    doc = pymupdf.open()
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 100, 100))
    pix.set_rect(pix.irect, (200, 200, 200))
    for _ in range(num_pages):
        page = doc.new_page()
        page.insert_image(pymupdf.Rect(0, 0, 100, 100), pixmap=pix)
    doc.save(path)
    doc.close()
