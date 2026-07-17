"""IndexPipeline: reconcile_full_vault() / reindex_path() / delete_path() — shared by CLI and watcher.

No FastMCP or watchdog.Observer imports here — this must be importable and runnable
standalone (see scripts/reindex.py).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import Enum
from pathlib import Path

from obsidian_ai.embeddings.base import EmbeddingProvider
from obsidian_ai.indexing import conflict_utils
from obsidian_ai.indexing.chunker import chunk
from obsidian_ai.indexing.hashing import sha256_file
from obsidian_ai.indexing.pdf_extractor import ScannedPdfError
from obsidian_ai.indexing.pdf_extractor import extract_chunks as extract_pdf_chunks
from obsidian_ai.indexing.state_store import StateStore
from obsidian_ai.models.chunk import Chunk, VectorRecord
from obsidian_ai.services.vault_service import VaultService
from obsidian_ai.vectorstore.base import VectorStore

logger = logging.getLogger(__name__)


class ReindexOutcome(Enum):
    UNCHANGED = "unchanged"
    INDEXED = "indexed"
    SKIPPED = "skipped"  # e.g. a scanned PDF with no extractable text


@dataclass
class ReconcileReport:
    indexed: list[str] = field(default_factory=list)
    unchanged: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    deleted: list[str] = field(default_factory=list)
    errors: dict[str, str] = field(default_factory=dict)


def _memory_type_for(path: str) -> str | None:
    parts = path.split("/")
    if len(parts) >= 2 and parts[0] == "_memory":
        return parts[1]
    return None


class IndexPipeline:
    def __init__(
        self,
        vault_path: Path,
        vault_service: VaultService,
        embedding_provider: EmbeddingProvider,
        vector_store: VectorStore,
        state_store: StateStore,
    ) -> None:
        self.vault_path = vault_path
        self.vault_service = vault_service
        self.embedding_provider = embedding_provider
        self.vector_store = vector_store
        self.state_store = state_store

    def _extract(self, relative_path: str, full_path: Path) -> tuple[list[Chunk], str]:
        """Returns (chunks, source_type). Raises ScannedPdfError for a PDF with no
        extractable text - the caller decides how to record that outcome."""
        if relative_path.lower().endswith(".pdf"):
            return extract_pdf_chunks(full_path), "pdf"
        note = self.vault_service.read_note(relative_path)
        return chunk(note.body), "md"

    def reindex_path(self, relative_path: str) -> ReindexOutcome:
        full_path = self.vault_path / relative_path
        new_hash = sha256_file(full_path)
        if self.state_store.get_hash(relative_path) == new_hash:
            return ReindexOutcome.UNCHANGED

        memory_type = _memory_type_for(relative_path)
        is_conflict = conflict_utils.is_conflict_copy(relative_path)

        try:
            chunks, source_type = self._extract(relative_path, full_path)
        except ScannedPdfError as exc:
            logger.warning("%s", exc)
            self.vector_store.delete_path(relative_path)
            self.state_store.set_hash(relative_path, new_hash, datetime.now(UTC).isoformat())
            return ReindexOutcome.SKIPPED

        texts = [c.text for c in chunks]
        vectors = self.embedding_provider.embed(texts) if texts else []

        records = [
            VectorRecord(
                id=f"{relative_path}#{i:04d}",
                path=relative_path,
                chunk_index=i,
                text=c.text,
                heading_trail=c.heading_trail,
                links=c.links,
                vector=vectors[i],
                is_memory=memory_type is not None,
                memory_type=memory_type,
                source_type=source_type,
                is_conflict_copy=is_conflict,
            )
            for i, c in enumerate(chunks)
        ]

        self.vector_store.upsert_chunks(records)
        self.vector_store.delete_stale(relative_path, keep_below=len(chunks))
        self.state_store.set_hash(relative_path, new_hash, datetime.now(UTC).isoformat())
        return ReindexOutcome.INDEXED

    def delete_path(self, relative_path: str) -> None:
        self.vector_store.delete_path(relative_path)
        self.state_store.remove(relative_path)

    def reconcile_full_vault(self) -> ReconcileReport:
        report = ReconcileReport()
        current_paths = [note.path for note in self.vault_service.list_notes()]
        current_paths += self.vault_service.list_pdfs()
        current_path_set = set(current_paths)
        known_paths = self.state_store.all_paths()

        total = len(current_paths)
        for n, path in enumerate(current_paths, start=1):
            try:
                outcome = self.reindex_path(path)
            except Exception as exc:  # noqa: BLE001 - one bad file must not abort the run
                logger.error("failed to index %s: %s", path, exc)
                report.errors[path] = str(exc)
                continue
            if outcome is ReindexOutcome.INDEXED:
                report.indexed.append(path)
            elif outcome is ReindexOutcome.SKIPPED:
                report.skipped.append(path)
            else:
                report.unchanged.append(path)
            if n % 25 == 0 or n == total:
                logger.info("indexed %d/%d files", n, total)

        for stale_path in sorted(known_paths - current_path_set):
            self.delete_path(stale_path)
            report.deleted.append(stale_path)

        return report
