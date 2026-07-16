"""EmbeddingProvider Protocol — the only interface IndexService depends on.

Swapping embedding providers means writing a new class satisfying this Protocol and
adding one branch in config.get_embedding_provider(); nothing else in the codebase
needs to change.
"""

from __future__ import annotations

from typing import Protocol


class EmbeddingProvider(Protocol):
    dimension: int

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Return one embedding vector per input text, in the same order."""
        ...
