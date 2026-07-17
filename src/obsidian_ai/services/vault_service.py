"""Filesystem I/O against VAULT_PATH: read/list/create/update notes, path-traversal guard."""

from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path

import frontmatter

from obsidian_ai.models.note import NoteContent, NoteMetadata


class PathTraversalError(ValueError):
    """Raised when a requested path resolves outside the vault root."""


class NoteNotFoundError(FileNotFoundError):
    """Raised when a requested note path does not exist."""


class NoteAlreadyExistsError(FileExistsError):
    """Raised when create_note() targets a path that already has a file."""


class InvalidNotePathError(ValueError):
    """Raised when a note path doesn't end in .md."""


class InvalidTrashPathError(ValueError):
    """Raised when a move_to_trash() target is the vault root or an internal/hidden path."""


class VaultService:
    def __init__(self, vault_path: Path) -> None:
        self.vault_path = vault_path.resolve()

    def _resolve(self, relative_path: str) -> Path:
        candidate = (self.vault_path / relative_path).resolve()
        if candidate != self.vault_path and self.vault_path not in candidate.parents:
            raise PathTraversalError(f"path escapes vault root: {relative_path!r}")
        return candidate

    def _resolve_note_path(self, relative_path: str) -> Path:
        if not relative_path.lower().endswith(".md"):
            raise InvalidNotePathError(f"note path must end in .md: {relative_path!r}")
        return self._resolve(relative_path)

    def read_note(self, relative_path: str) -> NoteContent:
        full_path = self._resolve(relative_path)
        if not full_path.is_file():
            raise NoteNotFoundError(relative_path)
        post = frontmatter.loads(full_path.read_text(encoding="utf-8"))
        return NoteContent(path=relative_path, frontmatter=dict(post.metadata), body=post.content)

    def _list_relative_paths(self, glob_pattern: str) -> list[str]:
        paths = []
        for path in sorted(self.vault_path.rglob(glob_pattern)):
            relative = path.relative_to(self.vault_path)
            if any(part.startswith(".") for part in relative.parts):
                continue
            paths.append(relative.as_posix())
        return paths

    def list_notes(self) -> list[NoteMetadata]:
        return [NoteMetadata(path=p) for p in self._list_relative_paths("*.md")]

    def list_pdfs(self) -> list[str]:
        return self._list_relative_paths("*.pdf")

    def create_note(
        self,
        relative_path: str,
        body: str = "",
        frontmatter_data: dict[str, object] | None = None,
    ) -> None:
        full_path = self._resolve_note_path(relative_path)
        if full_path.exists():
            raise NoteAlreadyExistsError(relative_path)
        full_path.parent.mkdir(parents=True, exist_ok=True)
        post = frontmatter.Post(body)
        for key, value in (frontmatter_data or {}).items():
            post[key] = value
        full_path.write_text(frontmatter.dumps(post, sort_keys=False), encoding="utf-8")

    def update_note(
        self,
        relative_path: str,
        frontmatter_updates: dict[str, object] | None = None,
        body: str | None = None,
    ) -> NoteContent:
        """Preserves untouched frontmatter keys and their order (see frontmatter_utils);
        known limitation: hand-written YAML comments in the frontmatter block do not
        survive this round-trip."""
        full_path = self._resolve_note_path(relative_path)
        if not full_path.is_file():
            raise NoteNotFoundError(relative_path)

        post = frontmatter.loads(full_path.read_text(encoding="utf-8"))
        if frontmatter_updates:
            for key, value in frontmatter_updates.items():
                post[key] = value
        if body is not None:
            post.content = body

        full_path.write_text(frontmatter.dumps(post, sort_keys=False), encoding="utf-8")
        return NoteContent(path=relative_path, frontmatter=dict(post.metadata), body=post.content)

    def paths_under(self, relative_path: str) -> list[str]:
        """All currently-indexable (*.md/*.pdf) paths equal to relative_path, or nested
        under it if relative_path is a folder. Used to know what to remove from the
        search index before/after moving something to trash."""
        candidates = [n.path for n in self.list_notes()] + self.list_pdfs()
        prefix = relative_path.rstrip("/") + "/"
        return [p for p in candidates if p == relative_path or p.startswith(prefix)]

    def move_to_trash(self, relative_path: str) -> str:
        """Moves a note or folder (and everything inside it) to .trash/ instead of
        deleting it - the same folder Obsidian's own "delete" action uses, so
        anything moved here can be recovered from within Obsidian afterward.

        Returns the new relative path the content was moved to.
        """
        if not relative_path or relative_path in (".", "/"):
            raise InvalidTrashPathError("refusing to trash the vault root")
        if any(part.startswith(".") for part in Path(relative_path).parts):
            raise InvalidTrashPathError(
                f"refusing to trash a hidden/internal path: {relative_path!r}"
            )

        full_path = self._resolve(relative_path)
        if not full_path.exists():
            raise NoteNotFoundError(relative_path)

        dest = self.vault_path / ".trash" / relative_path
        if dest.exists():
            timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
            dest = dest.parent / f"{dest.name} ({timestamp})"
        dest.parent.mkdir(parents=True, exist_ok=True)

        shutil.move(str(full_path), str(dest))
        return dest.relative_to(self.vault_path).as_posix()
