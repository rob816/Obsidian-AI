"""Chunker edge cases against real fixture files in tests/fixtures/sample_vault/."""

from pathlib import Path

import frontmatter

from obsidian_ai.indexing.chunker import chunk, extract_links

FIXTURES = Path(__file__).parent.parent / "fixtures" / "sample_vault"


def _body(filename: str) -> str:
    text = (FIXTURES / filename).read_text(encoding="utf-8")
    return frontmatter.loads(text).content


def test_empty_file_produces_no_chunks():
    assert chunk(_body("empty.md")) == []


def test_frontmatter_only_produces_no_chunks():
    assert chunk(_body("frontmatter_only.md")) == []


def test_no_headings_single_chunk_with_empty_trail():
    chunks = chunk(_body("no_headings.md"))
    assert len(chunks) == 1
    assert chunks[0].heading_trail == []
    assert "plain note" in chunks[0].text


def test_nested_headings_build_a_trail():
    chunks = chunk(_body("headings.md"))
    trails = [c.heading_trail for c in chunks]

    assert ["Top Level"] in trails
    assert ["Top Level", "Subsection One"] in trails
    assert ["Top Level", "Subsection One", "Deep Subsection"] in trails
    # Subsection Two is a sibling of Subsection One - the deep heading must have popped off.
    assert ["Top Level", "Subsection Two"] in trails


def test_oversized_code_block_stays_atomic():
    chunks = chunk(_body("code_block.md"))
    code_chunks = [c for c in chunks if "```python" in c.text]
    assert len(code_chunks) == 1
    assert code_chunks[0].text.count("```") == 2  # opening + closing fence, never split


def test_table_stays_atomic():
    chunks = chunk(_body("table.md"))
    table_chunks = [c for c in chunks if "| Alpha |" in c.text]
    assert len(table_chunks) == 1
    assert "| Beta  |" in table_chunks[0].text
    assert "| Gamma |" in table_chunks[0].text


def test_links_extracted_per_chunk():
    chunks = chunk(_body("wikilinks.md"))
    all_links = [link for c in chunks for link in c.links]
    assert "Some Note" in all_links
    assert "Other Note" in all_links  # alias/section suffix stripped
    assert "Third Note" in all_links
    assert "Fourth Note" in all_links


def test_extract_links_strips_alias_and_section():
    assert extract_links("[[Other Note#Section|Alias Text]]") == ["Other Note"]
    assert extract_links("[[Plain Link]]") == ["Plain Link"]
    assert extract_links("no links here") == []
