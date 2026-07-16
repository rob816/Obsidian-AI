"""NoteContent / NoteMetadata — shared vocabulary for VaultService, MemoryService, and tools."""

from dataclasses import dataclass, field
from typing import Any


@dataclass
class NoteMetadata:
    """A lightweight listing entry — no body content, just what list_notes() needs."""

    path: str  # vault-relative, POSIX separators


@dataclass
class NoteContent:
    """A full note: parsed frontmatter plus the markdown body (frontmatter stripped)."""

    path: str  # vault-relative, POSIX separators
    frontmatter: dict[str, Any] = field(default_factory=dict)
    body: str = ""
