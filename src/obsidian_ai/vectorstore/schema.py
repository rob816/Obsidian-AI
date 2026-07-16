"""ChunkRecord: the LanceDB table schema.

path and chunk_index are separate typed columns (not just baked into `id`) so that
stale-chunk cleanup after a file shrinks is a simple predicate rather than string
parsing - see LanceDBVectorStore.delete_stale.
"""

from __future__ import annotations

from lancedb.pydantic import LanceModel, Vector


def make_chunk_record_class(dimension: int) -> type[LanceModel]:
    """LanceDB needs the vector dimension baked into the schema class at creation time,
    so this is a factory rather than a fixed class - dimension comes from Settings."""

    class ChunkRecord(LanceModel):
        id: str
        path: str
        chunk_index: int
        text: str
        heading_trail: list[str]
        links: list[str]
        is_memory: bool
        memory_type: str | None = None
        source_type: str
        is_conflict_copy: bool
        vector: Vector(dimension)  # type: ignore[valid-type]

    return ChunkRecord
