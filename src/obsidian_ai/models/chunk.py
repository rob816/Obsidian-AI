"""Chunk — shared vocabulary between the chunker, embeddings, and vectorstore layers.

Deliberately a plain dataclass, not a pydantic model: chunks are produced internally by
the chunker from already-trusted note content, not parsed from untrusted external input,
so there's nothing here that needs validation.
"""

from dataclasses import dataclass, field


@dataclass
class Chunk:
    text: str
    heading_trail: list[str] = field(default_factory=list)
    links: list[str] = field(default_factory=list)


@dataclass
class VectorRecord:
    """A chunk plus its embedding and vault-level metadata, ready for a VectorStore.

    Deliberately not the LanceDB schema class itself - this is the vocabulary
    IndexService/IndexPipeline speak, translated to whatever a concrete VectorStore
    implementation needs internally (see vectorstore/lancedb_store.py).
    """

    id: str
    path: str
    chunk_index: int
    text: str
    heading_trail: list[str]
    links: list[str]
    vector: list[float]
    is_memory: bool = False
    memory_type: str | None = None
    source_type: str = "md"
    is_conflict_copy: bool = False


@dataclass
class SearchResult:
    path: str
    chunk_index: int
    text: str
    heading_trail: list[str]
    links: list[str]
    source_type: str
    is_conflict_copy: bool
    is_memory: bool
    memory_type: str | None
    score: float
