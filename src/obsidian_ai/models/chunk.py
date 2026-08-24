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


@dataclass
class SearchHit:
    """What a search tool actually sends to the model - deliberately thinner than SearchResult.

    SearchResult is the internal vocabulary: IndexService, the VectorStore Protocol and
    the tests all read its full field set, and the indexing tests use chunk_index /
    source_type / memory_type as their observation point. None of that needs to reach the
    model, and every field costs tokens once per result.

    Dropped on purpose:
    - is_conflict_copy is always False here - LanceDBVectorStore.search filters conflict
      copies out before returning, so it was a constant repeated once per hit.
    - is_memory and memory_type are readable from the path (_memory/{type}/...).
    - source_type is readable from the extension.
    - chunk_index isn't actionable; read_note takes a path.

    score is rounded because a float64 like 0.4821374464035034 spends characters on
    precision no decision uses.
    """

    path: str
    text: str
    heading_trail: list[str]
    links: list[str]
    score: float

    @classmethod
    def from_result(cls, result: SearchResult) -> "SearchHit":
        return cls(
            path=result.path,
            text=result.text,
            heading_trail=result.heading_trail,
            links=result.links,
            score=round(result.score, 3),
        )
