"""FastMCP instance, AppContext, and lifespan (startup reconciliation, watcher start/stop)."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass

from mcp.server.fastmcp import FastMCP

from obsidian_ai.config import Settings, get_embedding_provider, get_vector_store
from obsidian_ai.indexing.pipeline import IndexPipeline
from obsidian_ai.indexing.state_store import StateStore
from obsidian_ai.logging_setup import configure_logging
from obsidian_ai.services.index_service import IndexService
from obsidian_ai.services.memory_service import MemoryService
from obsidian_ai.services.vault_service import VaultService


@dataclass
class AppContext:
    settings: Settings
    vault_service: VaultService
    index_service: IndexService
    memory_service: MemoryService


def build_app_context(settings: Settings) -> AppContext:
    vault_service = VaultService(settings.vault_path)
    embedding_provider = get_embedding_provider(settings)
    vector_store = get_vector_store(settings)
    pipeline = IndexPipeline(
        vault_path=settings.vault_path,
        vault_service=vault_service,
        embedding_provider=embedding_provider,
        vector_store=vector_store,
        state_store=StateStore(settings.state_db_path),
    )
    index_service = IndexService(
        vector_store, embedding_provider, pipeline, write_lock_path=settings.write_lock_path
    )
    memory_service = MemoryService(vault_service)
    return AppContext(
        settings=settings,
        vault_service=vault_service,
        index_service=index_service,
        memory_service=memory_service,
    )


logger = logging.getLogger(__name__)


@asynccontextmanager
async def app_lifespan(server: FastMCP) -> AsyncIterator[AppContext]:
    settings = Settings()  # type: ignore[call-arg] # pydantic-settings populates required fields from .env
    configure_logging(log_file=settings.log_file_path)
    ctx = build_app_context(settings)

    if hasattr(ctx.index_service.embedding_provider, "health_check"):
        try:
            ctx.index_service.embedding_provider.health_check()
        except Exception as exc:  # noqa: BLE001 - log and continue; read-only tools don't need Ollama
            logger.error(
                "embedding provider health check failed at startup - search/create/update "
                "will fail until this is fixed: %s",
                exc,
            )

    logger.info("running startup reconciliation...")
    # Run in a thread so a slow first index doesn't block the event loop entirely -
    # the watcher/live tool calls that follow are still gated on this finishing first.
    report = await asyncio.to_thread(ctx.index_service.reconcile_full_vault)
    logger.info(
        "startup reconciliation done: indexed=%d unchanged=%d deleted=%d errors=%d",
        len(report.indexed),
        len(report.unchanged),
        len(report.deleted),
        len(report.errors),
    )

    ctx.index_service.start_watcher(settings.vault_path, settings.watch_debounce_ms / 1000)
    try:
        yield ctx
    finally:
        ctx.index_service.stop_watcher()


mcp = FastMCP("obsidian-ai", lifespan=app_lifespan)

# Importing these registers their @mcp.tool()-decorated functions on import.
from obsidian_ai.tools import (  # noqa: E402,F401
    context,
    create,
    list_notes,
    read,
    search,
    status,
    trash,
    update,
)


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
