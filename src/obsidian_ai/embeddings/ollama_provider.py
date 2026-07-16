"""OllamaEmbeddingProvider: batch embeddings via a local Ollama instance."""

from __future__ import annotations

import ollama


class OllamaEmbeddingProvider:
    def __init__(self, host: str, model: str, dimension: int) -> None:
        self.model = model
        self.dimension = dimension
        self._client = ollama.Client(host=host)

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        response = self._client.embed(model=self.model, input=texts)
        return [list(vec) for vec in response.embeddings]

    def health_check(self) -> None:
        """Raise a clear error if Ollama or the model is unreachable, rather than a
        confusing failure surfacing later as 'search returns nothing'."""
        try:
            self._client.embed(model=self.model, input=["health check"])
        except Exception as exc:  # noqa: BLE001 - deliberately broad, re-raised with context
            raise RuntimeError(
                f"Ollama embedding model {self.model!r} is unreachable at this host. "
                f"Is `ollama serve` running and has `ollama pull {self.model}` been run? "
                f"Underlying error: {exc}"
            ) from exc
