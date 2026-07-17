from pathlib import Path

import pytest

from obsidian_ai.services.vault_service import (
    InvalidNotePathError,
    InvalidTrashPathError,
    NoteAlreadyExistsError,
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


def test_list_notes_and_list_pdfs_ignore_log_files(tmp_path: Path):
    (tmp_path / "note.md").write_text("# Note")
    (tmp_path / "_logs").mkdir()
    (tmp_path / "_logs" / "server.log").write_text("log line 1\nlog line 2\n")

    service = VaultService(tmp_path)
    note_paths = {n.path for n in service.list_notes()}
    pdf_paths = set(service.list_pdfs())

    assert "note.md" in note_paths
    assert not any(p.endswith(".log") for p in note_paths | pdf_paths)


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


def test_create_note_writes_frontmatter_and_body(tmp_path: Path):
    service = VaultService(tmp_path)
    service.create_note("new.md", body="Hello there.", frontmatter_data={"title": "New"})

    note = service.read_note("new.md")
    assert note.frontmatter["title"] == "New"
    assert note.body == "Hello there."


def test_create_note_creates_missing_parent_directories(tmp_path: Path):
    service = VaultService(tmp_path)
    service.create_note("Projects/Nested/new.md", body="content")
    assert service.read_note("Projects/Nested/new.md").body == "content"


def test_create_note_refuses_to_overwrite_existing(tmp_path: Path):
    service = VaultService(tmp_path)
    service.create_note("existing.md", body="original")
    with pytest.raises(NoteAlreadyExistsError):
        service.create_note("existing.md", body="overwrite attempt")


def test_create_note_rejects_non_markdown_paths(tmp_path: Path):
    service = VaultService(tmp_path)
    with pytest.raises(InvalidNotePathError):
        service.create_note("not-markdown.txt", body="x")


def test_update_note_preserves_untouched_frontmatter_keys(tmp_path: Path):
    service = VaultService(tmp_path)
    service.create_note(
        "note.md", body="original body", frontmatter_data={"title": "Title", "tags": ["a"]}
    )

    updated = service.update_note("note.md", frontmatter_updates={"tags": ["a", "b"]})

    assert updated.frontmatter["title"] == "Title"
    assert updated.frontmatter["tags"] == ["a", "b"]
    assert updated.body == "original body"


def test_update_note_can_replace_body(tmp_path: Path):
    service = VaultService(tmp_path)
    service.create_note("note.md", body="old body", frontmatter_data={"title": "T"})

    updated = service.update_note("note.md", body="new body")

    assert updated.body == "new body"
    assert updated.frontmatter["title"] == "T"


def test_update_missing_note_raises(tmp_path: Path):
    service = VaultService(tmp_path)
    with pytest.raises(NoteNotFoundError):
        service.update_note("does-not-exist.md", body="x")


def test_move_to_trash_relocates_a_single_note(tmp_path: Path):
    service = VaultService(tmp_path)
    service.create_note("note.md", body="content")

    new_path = service.move_to_trash("note.md")

    assert new_path == ".trash/note.md"
    assert not (tmp_path / "note.md").exists()
    assert (tmp_path / ".trash" / "note.md").read_text() != ""
    assert "note.md" not in {n.path for n in service.list_notes()}


def test_move_to_trash_relocates_a_whole_folder(tmp_path: Path):
    service = VaultService(tmp_path)
    service.create_note("Test/a.md", body="a")
    service.create_note("Test/b.md", body="b")

    new_path = service.move_to_trash("Test")

    assert new_path == ".trash/Test"
    assert not (tmp_path / "Test").exists()
    assert (tmp_path / ".trash" / "Test" / "a.md").exists()
    assert (tmp_path / ".trash" / "Test" / "b.md").exists()
    assert not any(n.path.startswith("Test/") for n in service.list_notes())


def test_move_to_trash_disambiguates_name_collisions(tmp_path: Path):
    service = VaultService(tmp_path)
    service.create_note("note.md", body="first")
    service.move_to_trash("note.md")

    service.create_note("note.md", body="second")
    new_path = service.move_to_trash("note.md")

    assert new_path != ".trash/note.md"
    assert new_path.startswith(".trash/note.md (")
    # the first trashed copy must still be intact, not overwritten
    assert "first" in (tmp_path / ".trash" / "note.md").read_text()


def test_move_to_trash_rejects_hidden_paths(tmp_path: Path):
    service = VaultService(tmp_path)
    (tmp_path / ".obsidian").mkdir()
    (tmp_path / ".obsidian" / "config").write_text("{}")

    with pytest.raises(InvalidTrashPathError):
        service.move_to_trash(".obsidian/config")


def test_move_to_trash_rejects_vault_root(tmp_path: Path):
    service = VaultService(tmp_path)
    with pytest.raises(InvalidTrashPathError):
        service.move_to_trash("")


def test_move_to_trash_missing_path_raises(tmp_path: Path):
    service = VaultService(tmp_path)
    with pytest.raises(NoteNotFoundError):
        service.move_to_trash("does-not-exist.md")


def test_paths_under_matches_folder_contents_and_single_notes(tmp_path: Path):
    service = VaultService(tmp_path)
    service.create_note("Test/a.md", body="a")
    service.create_note("Test/b.md", body="b")
    service.create_note("outside.md", body="c")

    assert set(service.paths_under("Test")) == {"Test/a.md", "Test/b.md"}
    assert service.paths_under("outside.md") == ["outside.md"]
    assert service.paths_under("does-not-exist") == []
