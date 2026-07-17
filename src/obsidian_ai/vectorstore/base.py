"""VectorStore Protocol — the only interface IndexService depends on.

Swapping vector DBs means writing a new class satisfying this Protocol and adding one
branch in config.get_vector_store(); nothing else in the codebase needs to change.
"""

from __future__ import annotations

from typing import Protocol

from obsidian_ai.models.chunk import SearchResult, VectorRecord


class VectorStore(Protocol):
    def upsert_chunks(self, records: list[VectorRecord]) -> None:
        """Insert new chunks / update chunks whose id already exists."""
        ...

    def delete_stale(self, path: str, keep_below: int) -> None:
        """Remove any chunk for `path` with chunk_index >= keep_below."""
        ...

    def delete_path(self, path: str) -> None:
        """Remove all chunks for `path` (file was deleted)."""
        ...

    def search(
        self,
        vector: list[float],
        limit: int = 10,
        include_conflicts: bool = False,
    ) -> list[SearchResult]:
        """Vector similarity search. Excludes conflict-copy chunks by default."""
        ...

    def count_chunks(self) -> int:
        """Total number of indexed chunks (rows) across the whole vault."""
        ...

    def count_notes(self) -> int:
        """Number of distinct source files with at least one indexed chunk."""
        ...
