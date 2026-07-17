"""_memory/{type}/ conventions for durable facts (projects/preferences/decisions/goals/ideas).

The judgment of "is this worth remembering long-term" is made by the calling model,
not this service - this just enforces the naming convention (valid memory_type,
consistent filename slugging) so Claude doesn't have to hand-construct vault paths.
"""

from __future__ import annotations

import re

from obsidian_ai.services.vault_service import VaultService

MEMORY_ROOT = "_memory"
MEMORY_TYPES = ("projects", "preferences", "decisions", "goals", "ideas")


class InvalidMemoryTypeError(ValueError):
    """Raised when an unrecognized memory_type is requested."""


def _slugify(title: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    return slug or "untitled"


class MemoryService:
    def __init__(self, vault_service: VaultService) -> None:
        self.vault_service = vault_service

    def remember(
        self,
        memory_type: str,
        title: str,
        body: str = "",
        frontmatter_data: dict[str, object] | None = None,
    ) -> str:
        """Creates the note and returns its vault-relative path."""
        if memory_type not in MEMORY_TYPES:
            raise InvalidMemoryTypeError(
                f"unknown memory_type {memory_type!r}, expected one of {MEMORY_TYPES}"
            )
        relative_path = f"{MEMORY_ROOT}/{memory_type}/{_slugify(title)}.md"
        fm = dict(frontmatter_data or {})
        fm.setdefault("title", title)
        self.vault_service.create_note(relative_path, body=body, frontmatter_data=fm)
        return relative_path
