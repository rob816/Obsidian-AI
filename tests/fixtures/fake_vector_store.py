"""An in-memory fake VectorStore for unit-testing IndexPipeline without real LanceDB."""

from __future__ import annotations

import math

from obsidian_ai.models.chunk import SearchResult, VectorRecord


class FakeVectorStore:
    def __init__(self) -> None:
        self.records: dict[str, VectorRecord] = {}

    def upsert_chunks(self, records: list[VectorRecord]) -> None:
        for record in records:
            self.records[record.id] = record

    def delete_stale(self, path: str, keep_below: int) -> None:
        stale_ids = [
            rid for rid, r in self.records.items() if r.path == path and r.chunk_index >= keep_below
        ]
        for rid in stale_ids:
            del self.records[rid]

    def delete_path(self, path: str) -> None:
        stale_ids = [rid for rid, r in self.records.items() if r.path == path]
        for rid in stale_ids:
            del self.records[rid]

    def search(
        self,
        vector: list[float],
        limit: int = 10,
        include_conflicts: bool = False,
    ) -> list[SearchResult]:
        candidates = [
            r for r in self.records.values() if include_conflicts or not r.is_conflict_copy
        ]

        def distance(r: VectorRecord) -> float:
            return math.sqrt(sum((a - b) ** 2 for a, b in zip(vector, r.vector, strict=True)))

        candidates.sort(key=distance)
        return [
            SearchResult(
                path=r.path,
                chunk_index=r.chunk_index,
                text=r.text,
                heading_trail=r.heading_trail,
                links=r.links,
                source_type=r.source_type,
                is_conflict_copy=r.is_conflict_copy,
                is_memory=r.is_memory,
                memory_type=r.memory_type,
                score=distance(r),
            )
            for r in candidates[:limit]
        ]

    def count_chunks(self) -> int:
        return len(self.records)

    def count_notes(self) -> int:
        return len({r.path for r in self.records.values()})
