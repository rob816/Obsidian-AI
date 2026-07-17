"""Owns VectorStore + EmbeddingProvider + IndexPipeline; exposes search/get_context; serializes writes.

All mutating access to the vector store / state store (from tool calls AND the
watcher thread) goes through the lock here - reads (search/get_context) don't wait on
it. This also acquires a cross-process file lock: Claude Desktop spawns one server
subprocess PER OPEN CHAT that references this tool, so with more than one chat open,
multiple independent processes share the same on-disk index. threading.Lock alone
does nothing across processes - verified experimentally that two concurrent processes
writing at once can produce duplicate rows for the same note without it.
"""

from __future__ import annotations

import logging
import threading
import time
from pathlib import Path

from obsidian_ai.embeddings.base import EmbeddingProvider
from obsidian_ai.indexing.cross_process_lock import CrossProcessLock
from obsidian_ai.indexing.pipeline import IndexPipeline, ReconcileReport, ReindexOutcome
from obsidian_ai.indexing.watcher import VaultWatcher
from obsidian_ai.models.chunk import SearchResult
from obsidian_ai.vectorstore.base import VectorStore

logger = logging.getLogger(__name__)

# How long a path stays "recently written by us" after a tool-triggered write. The
# live watcher independently notices that same filesystem write a few hundred ms
# later (it can't tell "Claude wrote this via a tool" from "the user edited this in
# Obsidian") and would otherwise redundantly reindex/log it a second time. This
# window just needs to comfortably outlast the watcher's debounce interval.
#
# Trade-off, accepted deliberately: two genuinely different edits to the same file
# within this window would have the second one suppressed too, leaving the index
# briefly stale until the next edit or server restart's reconciliation catches it up.
# For a single-user vault this is judged unlikely enough, and self-healing enough,
# not to be worth more machinery than a time window.
SELF_WRITE_SUPPRESS_SECONDS = 2.0


class IndexService:
    def __init__(
        self,
        vector_store: VectorStore,
        embedding_provider: EmbeddingProvider,
        pipeline: IndexPipeline,
        write_lock_path: Path,
    ) -> None:
        self.vector_store = vector_store
        self.embedding_provider = embedding_provider
        self.pipeline = pipeline
        self._write_lock = threading.Lock()
        self._cross_process_lock = CrossProcessLock(write_lock_path)
        self._watcher: VaultWatcher | None = None
        self._recently_written: dict[str, float] = {}
        self._recently_written_lock = threading.Lock()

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
        with self._write_lock, self._cross_process_lock:
            outcome = self.pipeline.reindex_path(relative_path)
        self._mark_self_written(relative_path)
        return outcome

    def delete_path(self, relative_path: str) -> None:
        with self._write_lock, self._cross_process_lock:
            self.pipeline.delete_path(relative_path)
        self._mark_self_written(relative_path)

    def reconcile_full_vault(self) -> ReconcileReport:
        with self._write_lock, self._cross_process_lock:
            return self.pipeline.reconcile_full_vault()

    def _mark_self_written(self, relative_path: str) -> None:
        now = time.monotonic()
        with self._recently_written_lock:
            self._recently_written[relative_path] = now
            stale = [
                path
                for path, ts in self._recently_written.items()
                if now - ts > SELF_WRITE_SUPPRESS_SECONDS
            ]
            for path in stale:
                del self._recently_written[path]

    def _is_recently_self_written(self, relative_path: str) -> bool:
        # Deliberately does NOT consume/delete the entry on a hit - the watcher can
        # (and does, in practice) fire more than once for a single write, and every
        # one of those needs to see the same "yes, we already know about this" answer
        # until the window expires, not just the first.
        with self._recently_written_lock:
            ts = self._recently_written.get(relative_path)
            return ts is not None and time.monotonic() - ts < SELF_WRITE_SUPPRESS_SECONDS

    def _handle_watcher_change(self, relative_path: str) -> None:
        if self._is_recently_self_written(relative_path):
            logger.debug("watcher: suppressing self-triggered change for %s", relative_path)
            return
        logger.info("watcher: change detected for %s", relative_path)
        self.reindex_path(relative_path)

    def _handle_watcher_remove(self, relative_path: str) -> None:
        if self._is_recently_self_written(relative_path):
            logger.debug("watcher: suppressing self-triggered removal for %s", relative_path)
            return
        logger.info("watcher: removal detected for %s", relative_path)
        self.delete_path(relative_path)

    def start_watcher(self, vault_path: Path, debounce_seconds: float) -> None:
        if self._watcher is not None:
            return
        self._watcher = VaultWatcher(
            vault_path=vault_path,
            on_change=self._handle_watcher_change,
            on_remove=self._handle_watcher_remove,
            debounce_seconds=debounce_seconds,
        )
        self._watcher.start()

    def stop_watcher(self) -> None:
        if self._watcher is not None:
            self._watcher.stop()
            self._watcher = None
