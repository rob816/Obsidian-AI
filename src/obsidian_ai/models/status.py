"""SystemStatus / ReconciliationSummary — get_status tool's read-only diagnostic snapshot."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ReconciliationSummary:
    """Outcome counts from the last full-vault reconciliation (startup catch-up pass)."""

    completed_at: str  # ISO 8601 UTC timestamp
    indexed: int
    unchanged: int
    skipped: int
    deleted: int
    errors: int


@dataclass
class SystemStatus:
    vault_path: str
    ollama_reachable: bool
    ollama_error: str | None
    embedding_model: str
    watcher_running: bool
    indexed_chunk_count: int
    indexed_note_count: int
    vault_file_count: int
    last_reconciliation: ReconciliationSummary | None
