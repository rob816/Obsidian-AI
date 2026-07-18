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
class DriveSyncStatus:
    """Best-effort Google Drive for Desktop sync state - see indexing/drive_sync_status.py.
    `available=False` means no signal could be obtained (Drive not detected, vault not
    under a Drive folder, or its internal schema didn't match what we expect) - never
    treat that as "not synced," just as "unknown"."""

    available: bool
    synced_count: int = 0
    pending_count: int = 0
    unknown_count: int = 0
    error: str | None = None


@dataclass
class FilenameCompatIssue:
    """A vault path whose name can't survive every synced platform - see
    indexing/filename_compat.py. `problem` says what's wrong and where it breaks."""

    path: str
    problem: str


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
    drive_sync: DriveSyncStatus
    incompatible_filenames: list[FilenameCompatIssue]
