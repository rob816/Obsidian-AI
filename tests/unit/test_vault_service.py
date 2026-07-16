from pathlib import Path

import pytest

from obsidian_ai.services.vault_service import (
    NoteNotFoundError,
    PathTraversalError,
    VaultService,
)

FIXTURES = Path(__file__).parent.parent / "fixtures" / "sample_vault"


def test_list_notes_finds_markdown_files_recursively():
    service = VaultService(FIXTURES)
    paths = {note.path for note in service.list_notes()}

    assert "headings.md" in paths
    assert "Projects/Project A.md" in paths
    assert "Robin's Notes.md" in paths


def test_list_notes_excludes_hidden_folders():
    service = VaultService(FIXTURES)
    paths = {note.path for note in service.list_notes()}

    assert not any(".trash" in p for p in paths)


def test_read_note_parses_frontmatter_and_body():
    service = VaultService(FIXTURES)
    note = service.read_note("headings.md")

    assert note.frontmatter["title"] == "Headings Sample"
    assert "Top Level" in note.body


def test_read_note_handles_apostrophe_filenames():
    service = VaultService(FIXTURES)
    note = service.read_note("Robin's Notes.md")
    assert "apostrophe" in note.body


def test_read_missing_note_raises():
    service = VaultService(FIXTURES)
    with pytest.raises(NoteNotFoundError):
        service.read_note("does-not-exist.md")


def test_path_traversal_is_blocked(tmp_path: Path):
    vault = tmp_path / "vault"
    vault.mkdir()
    (vault / "real.md").write_text("real note")
    outside = tmp_path / "outside.md"
    outside.write_text("secret")

    service = VaultService(vault)
    with pytest.raises(PathTraversalError):
        service.read_note("../outside.md")
