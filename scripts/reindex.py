"""CLI: one-shot full vault reconciliation. Reuses IndexPipeline.reconcile_full_vault()."""

from __future__ import annotations

import sys

from obsidian_ai.config import Settings, get_embedding_provider, get_vector_store
from obsidian_ai.indexing.cross_process_lock import CrossProcessLock
from obsidian_ai.indexing.pipeline import IndexPipeline
from obsidian_ai.indexing.state_store import StateStore
from obsidian_ai.logging_setup import configure_logging
from obsidian_ai.services.vault_service import VaultService


def main() -> None:
    settings = Settings()  # type: ignore[call-arg] # pydantic-settings populates required fields from .env
    configure_logging(log_file=settings.log_file_path)

    embedding_provider = get_embedding_provider(settings)
    if hasattr(embedding_provider, "health_check"):
        embedding_provider.health_check()

    pipeline = IndexPipeline(
        vault_path=settings.vault_path,
        vault_service=VaultService(settings.vault_path),
        embedding_provider=embedding_provider,
        vector_store=get_vector_store(settings),
        state_store=StateStore(settings.state_db_path),
    )

    # A real MCP server process may be running concurrently (e.g. Claude Desktop
    # with an open chat) - this must not race with its writes to the same index.
    with CrossProcessLock(settings.write_lock_path):
        report = pipeline.reconcile_full_vault()
    print(
        f"indexed={len(report.indexed)} unchanged={len(report.unchanged)} "
        f"skipped={len(report.skipped)} deleted={len(report.deleted)} "
        f"errors={len(report.errors)}",
        file=sys.stderr,
    )
    for path in report.skipped:
        print(f"  SKIPPED {path}: no extractable text (likely a scanned PDF)", file=sys.stderr)
    for path, error in report.errors.items():
        print(f"  ERROR {path}: {error}", file=sys.stderr)


if __name__ == "__main__":
    main()
