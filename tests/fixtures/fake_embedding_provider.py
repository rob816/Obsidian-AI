"""A deterministic fake EmbeddingProvider — no network, no real Ollama, used everywhere
in tests so CI never depends on embedding *quality*, only pipeline *correctness*.
"""

from __future__ import annotations

import hashlib


class FakeEmbeddingProvider:
    def __init__(self, dimension: int = 8) -> None:
        self.dimension = dimension

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._vector_for(text) for text in texts]

    def _vector_for(self, text: str) -> list[float]:
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        return [b / 255.0 for b in digest[: self.dimension]]
