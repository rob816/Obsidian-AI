"""Filesystem I/O against VAULT_PATH: read/list notes, path-traversal guard.

create_note()/update_note() are added in Milestone 5 — this milestone is read-only.
"""

from __future__ import annotations

from pathlib import Path

import frontmatter

from obsidian_ai.models.note import NoteContent, NoteMetadata


class PathTraversalError(ValueError):
    """Raised when a requested path resolves outside the vault root."""


class NoteNotFoundError(FileNotFoundError):
    """Raised when a requested note path does not exist."""


class VaultService:
    def __init__(self, vault_path: Path) -> None:
        self.vault_path = vault_path.resolve()

    def _resolve(self, relative_path: str) -> Path:
        candidate = (self.vault_path / relative_path).resolve()
        if candidate != self.vault_path and self.vault_path not in candidate.parents:
            raise PathTraversalError(f"path escapes vault root: {relative_path!r}")
        return candidate

    def read_note(self, relative_path: str) -> NoteContent:
        full_path = self._resolve(relative_path)
        if not full_path.is_file():
            raise NoteNotFoundError(relative_path)
        post = frontmatter.loads(full_path.read_text(encoding="utf-8"))
        return NoteContent(path=relative_path, frontmatter=dict(post.metadata), body=post.content)

    def list_notes(self) -> list[NoteMetadata]:
        notes = []
        for path in sorted(self.vault_path.rglob("*.md")):
            relative_parts = path.relative_to(self.vault_path).parts
            if any(part.startswith(".") for part in relative_parts):
                continue
            notes.append(NoteMetadata(path=path.relative_to(self.vault_path).as_posix()))
        return notes
