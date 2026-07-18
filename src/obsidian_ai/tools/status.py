"""get_status MCP tool — read-only health snapshot of the local pieces this server
depends on, so "is everything working?" can be answered from inside a chat instead
of a terminal.
"""

from __future__ import annotations

import logging

from mcp.server.fastmcp import Context

from obsidian_ai.indexing.drive_sync_status import check_drive_sync_status
from obsidian_ai.indexing.filename_compat import check_filename_compat
from obsidian_ai.models.status import DriveSyncStatus, SystemStatus
from obsidian_ai.server import AppContext, mcp

logger = logging.getLogger(__name__)


@mcp.tool()
def get_status(ctx: Context) -> SystemStatus:
    """Report the health of the local pieces backing this server: whether the
    embedding provider (Ollama) is reachable, whether the background file watcher
    is running, how many notes/chunks are currently indexed vs. how many indexable
    files exist in the vault, the outcome of the last full-vault reconciliation, and
    (best-effort) how many of those files Google Drive for Desktop has confirmed
    synced to the cloud, if the vault lives in a Drive-mirrored folder. Also lists
    vault filenames that can't survive every platform the vault syncs to
    (Windows/Android forbid characters that macOS allows) - such names sync
    inconsistently or fail outright on other devices.

    Always safe to call - read-only, no vault writes.
    """
    app: AppContext = ctx.request_context.lifespan_context
    index_service = app.index_service

    ollama_reachable = True
    ollama_error: str | None = None
    health_check = getattr(index_service.embedding_provider, "health_check", None)
    if health_check is not None:
        try:
            health_check()
        except Exception as exc:  # noqa: BLE001 - reporting the failure IS the point
            ollama_reachable = False
            ollama_error = str(exc)

    relative_paths = [
        n.path for n in app.vault_service.list_notes()
    ] + app.vault_service.list_pdfs()

    if app.settings.drive_sync_status_enabled:
        drive_sync = check_drive_sync_status(app.settings.vault_path, relative_paths)
    else:
        drive_sync = DriveSyncStatus(
            available=False, error="disabled via DRIVE_SYNC_STATUS_ENABLED"
        )

    status = SystemStatus(
        vault_path=str(app.settings.vault_path),
        ollama_reachable=ollama_reachable,
        ollama_error=ollama_error,
        embedding_model=app.settings.embedding_model,
        watcher_running=index_service.watcher_running,
        indexed_chunk_count=index_service.vector_store.count_chunks(),
        indexed_note_count=index_service.vector_store.count_notes(),
        vault_file_count=len(relative_paths),
        last_reconciliation=index_service.last_reconciliation,
        drive_sync=drive_sync,
        incompatible_filenames=check_filename_compat(relative_paths),
    )
    logger.info(
        "get_status ollama_reachable=%s watcher_running=%s indexed_notes=%d/%d",
        status.ollama_reachable,
        status.watcher_running,
        status.indexed_note_count,
        status.vault_file_count,
    )
    return status
