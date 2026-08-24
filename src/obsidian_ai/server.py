"""FastMCP instance, AppContext, and lifespan (startup reconciliation, watcher start/stop)."""

from __future__ import annotations

import asyncio
import inspect
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError

from obsidian_ai.config import Settings, get_embedding_provider, get_vector_store
from obsidian_ai.indexing.pipeline import IndexPipeline
from obsidian_ai.indexing.state_store import StateStore
from obsidian_ai.logging_setup import configure_logging
from obsidian_ai.services.index_service import IndexService
from obsidian_ai.services.memory_service import MemoryService
from obsidian_ai.services.vault_service import VaultService
from obsidian_ai.vault_map import render_vault_map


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


def install_vault_map(ctx: AppContext) -> None:
    """Append the vault's current file list to read_note's tool description.

    Measured against Claude Desktop 1.34493.1 on 2026-08-24: that client drops the MCP
    `instructions` field and does not auto-load resources, so a tool description is the
    only surface whose content is in the model's context before its first tool call.
    With the map there, Claude calls read_note with the right path directly instead of
    running search_notes first - ~62% fewer tool-output tokens and one fewer round trip
    on an "explain note X" question.

    Called from the lifespan, which completes before any tools/list request is served,
    so the description is always in place by the time the client asks for it. Claude
    Desktop spawns one server process per open chat and therefore re-fetches tools/list
    per chat, which is what keeps this map fresh as notes are added - no invalidation
    machinery needed. A note created mid-chat is the one gap; list_notes still covers it.
    """
    from obsidian_ai.tools.read import read_note

    paths = [note.path for note in ctx.vault_service.list_notes()]
    paths += ctx.vault_service.list_pdfs()
    vault_map = render_vault_map(paths, max_paths=ctx.settings.vault_map_max_paths)
    if not vault_map:
        logger.info("vault map: vault is empty, leaving read_note's description alone")
        return

    base_description = inspect.getdoc(read_note) or ""
    # add_tool returns the EXISTING tool rather than replacing it when the name is
    # already registered, so the old registration has to go first.
    try:
        mcp.remove_tool("read_note")
    except ToolError:
        # Only reachable if this module got imported twice under different names (e.g.
        # `python -m obsidian_ai.server`, which builds a second FastMCP instance with no
        # tools on it). The console script entry point doesn't do that.
        logger.warning("vault map: read_note is not registered on this instance, skipping")
        return
    # structured_output=False must be repeated here: re-registering read_note without it
    # would quietly restore the outputSchema and the duplicated result copy.
    mcp.add_tool(
        read_note,
        description=f"{base_description}\n\n{vault_map}",
        structured_output=False,
    )
    logger.info("vault map: %d paths added to read_note's description", len(paths))


@asynccontextmanager
async def app_lifespan(server: FastMCP) -> AsyncIterator[AppContext]:
    settings = Settings()  # type: ignore[call-arg] # pydantic-settings populates required fields from .env
    configure_logging(log_file=settings.log_file_path)
    ctx = build_app_context(settings)

    if settings.vault_map_enabled:
        try:
            install_vault_map(ctx)
        except Exception as exc:  # noqa: BLE001 - a context optimization must never
            # take the server down; without the map Claude just searches first, as before.
            logger.error("vault map: could not install, continuing without it: %s", exc)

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
