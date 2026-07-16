"""CLI: one-shot full vault reconciliation. Reuses IndexPipeline.reconcile_full_vault()."""

from __future__ import annotations

import logging
import sys

from obsidian_ai.config import Settings, get_embedding_provider, get_vector_store
from obsidian_ai.indexing.pipeline import IndexPipeline
from obsidian_ai.indexing.state_store import StateStore
from obsidian_ai.services.vault_service import VaultService


def main() -> None:
    logging.basicConfig(level=logging.INFO, stream=sys.stderr, format="%(message)s")
    settings = Settings()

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

    report = pipeline.reconcile_full_vault()
    print(
        f"indexed={len(report.indexed)} unchanged={len(report.unchanged)} "
        f"deleted={len(report.deleted)} errors={len(report.errors)}",
        file=sys.stderr,
    )
    for path, error in report.errors.items():
        print(f"  ERROR {path}: {error}", file=sys.stderr)


if __name__ == "__main__":
    main()
