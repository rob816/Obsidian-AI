from pathlib import Path

from obsidian_ai.indexing.watcher import is_hidden_path, is_indexable


def test_hidden_path_detects_dotfile_folders():
    assert is_hidden_path((".trash", "deleted.md")) is True
    assert is_hidden_path((".obsidian", "config")) is True
    assert is_hidden_path(("Projects", "note.md")) is False
    assert is_hidden_path(("note.md",)) is False


def test_is_indexable_matches_markdown_and_pdf():
    assert is_indexable(Path("note.md")) is True
    assert is_indexable(Path("note.MD")) is True
    assert is_indexable(Path("document.pdf")) is True
    assert is_indexable(Path("document.PDF")) is True
    assert is_indexable(Path("image.png")) is False
    assert is_indexable(Path("note.md.bak")) is False
    # Log files are safe to point inside the vault (e.g. a _logs/ folder) precisely
    # because .log is never in this allowlist - this test locks in that invariant.
    assert is_indexable(Path("server.log")) is False
