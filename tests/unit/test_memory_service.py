from pathlib import Path

import pytest

from obsidian_ai.services.memory_service import InvalidMemoryTypeError, MemoryService
from obsidian_ai.services.vault_service import VaultService


def test_remember_creates_note_under_memory_type_subtree(tmp_path: Path):
    vault_service = VaultService(tmp_path)
    memory_service = MemoryService(vault_service)

    relative_path = memory_service.remember("goals", title="Learn Rust", body="Some notes.")

    assert relative_path == "_memory/goals/learn-rust.md"
    note = vault_service.read_note(relative_path)
    assert note.frontmatter["title"] == "Learn Rust"
    assert note.body == "Some notes."


def test_remember_rejects_unknown_memory_type(tmp_path: Path):
    memory_service = MemoryService(VaultService(tmp_path))
    with pytest.raises(InvalidMemoryTypeError):
        memory_service.remember("not-a-real-type", title="X", body="")


def test_remember_slugifies_titles_with_punctuation(tmp_path: Path):
    memory_service = MemoryService(VaultService(tmp_path))
    relative_path = memory_service.remember(
        "decisions", title="Use Postgres, not MySQL!", body=""
    )
    assert relative_path == "_memory/decisions/use-postgres-not-mysql.md"
