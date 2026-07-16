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
