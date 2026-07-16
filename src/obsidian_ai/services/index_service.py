"""Owns VectorStore + EmbeddingProvider + IndexPipeline; exposes search/get_context; serializes writes.

All mutating access to the vector store / state store (from tool calls AND, from
Milestone 4 onward, the watcher thread) goes through the single lock here - reads
(search/get_context) don't wait on it.
"""

from __future__ import annotations

import threading

from obsidian_ai.embeddings.base import EmbeddingProvider
from obsidian_ai.indexing.pipeline import IndexPipeline, ReconcileReport
from obsidian_ai.models.chunk import SearchResult
from obsidian_ai.vectorstore.base import VectorStore


class IndexService:
    def __init__(
        self,
        vector_store: VectorStore,
        embedding_provider: EmbeddingProvider,
        pipeline: IndexPipeline,
    ) -> None:
        self.vector_store = vector_store
        self.embedding_provider = embedding_provider
        self.pipeline = pipeline
        self._write_lock = threading.Lock()

    def search(
        self,
        query: str,
        limit: int = 10,
        include_conflicts: bool = False,
    ) -> list[SearchResult]:
        vector = self.embedding_provider.embed([query])[0]
        return self.vector_store.search(vector, limit=limit, include_conflicts=include_conflicts)

    def get_context(self, query: str, limit: int = 10) -> list[SearchResult]:
        """Same as search() for now - memory-weighted prioritization is a Milestone 7
        follow-up once real usage shows whether the plain is_memory filter is too coarse."""
        return self.search(query, limit=limit)

    def reindex_path(self, relative_path: str) -> bool:
        with self._write_lock:
            return self.pipeline.reindex_path(relative_path)

    def delete_path(self, relative_path: str) -> None:
        with self._write_lock:
            self.pipeline.delete_path(relative_path)

    def reconcile_full_vault(self) -> ReconcileReport:
        with self._write_lock:
            return self.pipeline.reconcile_full_vault()
