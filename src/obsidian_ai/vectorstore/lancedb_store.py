"""LanceDBVectorStore: embedded local LanceDB table, merge_insert-based upsert, stale-chunk cleanup."""

from __future__ import annotations

from pathlib import Path

import lancedb

from obsidian_ai.models.chunk import SearchResult, VectorRecord
from obsidian_ai.vectorstore.schema import make_chunk_record_class

TABLE_NAME = "chunks"


def _escape(value: str) -> str:
    """Escape single quotes for LanceDB's SQL-like (DataFusion) filter predicates.

    Obsidian filenames can legally contain apostrophes - untested here breaks the
    first time a real note like "Robin's Notes.md" is edited.
    """
    return value.replace("'", "''")


class LanceDBVectorStore:
    def __init__(self, db_path: Path, dimension: int) -> None:
        self._db = lancedb.connect(str(db_path))
        self._record_cls = make_chunk_record_class(dimension)
        if TABLE_NAME in self._db.list_tables().tables:
            self._table = self._db.open_table(TABLE_NAME)
        else:
            self._table = self._db.create_table(TABLE_NAME, schema=self._record_cls)

    def upsert_chunks(self, records: list[VectorRecord]) -> None:
        if not records:
            return
        rows = [
            {
                "id": r.id,
                "path": r.path,
                "chunk_index": r.chunk_index,
                "text": r.text,
                "heading_trail": r.heading_trail,
                "links": r.links,
                "is_memory": r.is_memory,
                "memory_type": r.memory_type,
                "source_type": r.source_type,
                "is_conflict_copy": r.is_conflict_copy,
                "vector": r.vector,
            }
            for r in records
        ]
        (
            self._table.merge_insert("id")
            .when_matched_update_all()
            .when_not_matched_insert_all()
            .execute(rows)
        )

    def delete_stale(self, path: str, keep_below: int) -> None:
        escaped = _escape(path)
        self._table.delete(f"path = '{escaped}' AND chunk_index >= {keep_below}")

    def delete_path(self, path: str) -> None:
        escaped = _escape(path)
        self._table.delete(f"path = '{escaped}'")

    def search(
        self,
        vector: list[float],
        limit: int = 10,
        include_conflicts: bool = False,
    ) -> list[SearchResult]:
        query = self._table.search(vector).limit(limit)
        if not include_conflicts:
            query = query.where("is_conflict_copy = false")
        rows = query.to_list()
        return [
            SearchResult(
                path=row["path"],
                chunk_index=row["chunk_index"],
                text=row["text"],
                heading_trail=row["heading_trail"],
                links=row["links"],
                source_type=row["source_type"],
                is_conflict_copy=row["is_conflict_copy"],
                is_memory=row["is_memory"],
                memory_type=row["memory_type"],
                score=row["_distance"],
            )
            for row in rows
        ]

    def count_chunks(self) -> int:
        return self._table.count_rows()

    def count_notes(self) -> int:
        # No cheap distinct-count in the LanceDB query builder - pulling the path
        # column is fine at this project's scale (a single vault's worth of notes).
        paths = self._table.to_arrow().column("path").to_pylist()
        return len(set(paths))
