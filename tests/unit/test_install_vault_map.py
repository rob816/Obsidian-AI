"""Guards the one non-obvious mechanic in install_vault_map().

FastMCP's add_tool() returns the EXISTING tool instead of replacing it when the name is
already registered, so appending the map requires remove_tool() first. Without that the
whole feature silently no-ops while every log line still claims success - exactly the
kind of failure a unit test should catch rather than a chat.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pytest

from obsidian_ai.server import AppContext, install_vault_map, mcp
from obsidian_ai.services.vault_service import VaultService


@dataclass
class FakeSettings:
    vault_map_max_paths: int = 300


def _description() -> str:
    tool = mcp._tool_manager.get_tool("read_note")
    assert tool is not None
    return tool.description


@pytest.fixture
def restore_read_note():
    """The mcp instance is module-level global state; put it back after each test."""
    original = _description()
    yield
    from obsidian_ai.tools.read import read_note

    mcp.remove_tool("read_note")
    # structured_output=False must be repeated on every re-registration, here included:
    # restoring without it leaks an outputSchema into the shared mcp instance and every
    # later test sees it (test_tool_surface catches exactly that).
    mcp.add_tool(read_note, description=original, structured_output=False)


def _context(vault_path: Path, max_paths: int = 300) -> AppContext:
    # Only vault_service and settings.vault_map_max_paths are touched by the installer.
    return AppContext(
        settings=FakeSettings(vault_map_max_paths=max_paths),  # type: ignore[arg-type]
        vault_service=VaultService(vault_path),
        index_service=None,  # type: ignore[arg-type]
        memory_service=None,  # type: ignore[arg-type]
    )


def test_map_is_appended_to_read_notes_description(tmp_path, restore_read_note):
    (tmp_path / "Projects").mkdir()
    (tmp_path / "Projects" / "Project A.md").write_text("body", encoding="utf-8")
    (tmp_path / "Home.md").write_text("body", encoding="utf-8")

    before = _description()
    install_vault_map(_context(tmp_path))
    after = _description()

    assert "Projects/Project A.md" in after
    assert "Home.md" in after
    # The original docstring must survive - the map is appended, not a replacement.
    assert before in after


def test_empty_vault_leaves_the_description_untouched(tmp_path, restore_read_note):
    before = _description()
    install_vault_map(_context(tmp_path))
    assert _description() == before


def test_hidden_and_non_indexable_files_stay_out_of_the_map(tmp_path, restore_read_note):
    (tmp_path / ".trash").mkdir()
    (tmp_path / ".trash" / "deleted.md").write_text("body", encoding="utf-8")
    (tmp_path / "notes.txt").write_text("body", encoding="utf-8")
    (tmp_path / "Keep.md").write_text("body", encoding="utf-8")

    install_vault_map(_context(tmp_path))
    after = _description()

    assert "Keep.md" in after
    assert "deleted.md" not in after
    assert "notes.txt" not in after


def test_pdfs_are_included(tmp_path, restore_read_note):
    (tmp_path / "Keep.md").write_text("body", encoding="utf-8")
    (tmp_path / "scan.pdf").write_bytes(b"%PDF-1.4 not really a pdf")

    install_vault_map(_context(tmp_path))
    assert "scan.pdf" in _description()
