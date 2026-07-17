"""Owns VectorStore + EmbeddingProvider + IndexPipeline; exposes search/get_context; serializes writes.

All mutating access to the vector store / state store (from tool calls AND, from the
watcher thread) goes through the single lock here - reads (search/get_context) don't
wait on it.
"""

from __future__ import annotations

import threading
from pathlib import Path

from obsidian_ai.embeddings.base import EmbeddingProvider
from obsidian_ai.indexing.pipeline import IndexPipeline, ReconcileReport, ReindexOutcome
from obsidian_ai.indexing.watcher import VaultWatcher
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
        self._watcher: VaultWatcher | None = None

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

    def reindex_path(self, relative_path: str) -> ReindexOutcome:
        with self._write_lock:
            return self.pipeline.reindex_path(relative_path)

    def delete_path(self, relative_path: str) -> None:
        with self._write_lock:
            self.pipeline.delete_path(relative_path)

    def reconcile_full_vault(self) -> ReconcileReport:
        with self._write_lock:
            return self.pipeline.reconcile_full_vault()

    def start_watcher(self, vault_path: Path, debounce_seconds: float) -> None:
        if self._watcher is not None:
            return
        self._watcher = VaultWatcher(
            vault_path=vault_path,
            on_change=self.reindex_path,
            on_remove=self.delete_path,
            debounce_seconds=debounce_seconds,
        )
        self._watcher.start()

    def stop_watcher(self) -> None:
        if self._watcher is not None:
            self._watcher.stop()
            self._watcher = None
