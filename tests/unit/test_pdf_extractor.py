from pathlib import Path

import pytest

from obsidian_ai.indexing.pdf_extractor import ScannedPdfError, extract_chunks
from tests.fixtures.pdf_helpers import make_digital_pdf, make_scanned_pdf


def test_extracts_one_chunk_per_page(tmp_path: Path):
    pdf_path = tmp_path / "digital.pdf"
    make_digital_pdf(pdf_path, ["First page text.", "Second page text."])

    chunks = extract_chunks(pdf_path)

    assert len(chunks) == 2
    assert "First page text." in chunks[0].text
    assert chunks[0].heading_trail == ["Page 1"]
    assert "Second page text." in chunks[1].text
    assert chunks[1].heading_trail == ["Page 2"]


def test_scanned_pdf_raises_scanned_pdf_error(tmp_path: Path):
    pdf_path = tmp_path / "scanned.pdf"
    make_scanned_pdf(pdf_path, num_pages=2)

    with pytest.raises(ScannedPdfError):
        extract_chunks(pdf_path)


def test_blank_pages_are_skipped_but_others_kept(tmp_path: Path):
    pdf_path = tmp_path / "mixed.pdf"
    make_digital_pdf(pdf_path, ["Real content here.", ""])

    chunks = extract_chunks(pdf_path)

    assert len(chunks) == 1
    assert "Real content here." in chunks[0].text
