"""FastMCP instance, AppContext, and lifespan.

Milestone 3 scope: wires up read-only tools against whatever index already exists on
disk (built via scripts/reindex.py). Startup reconciliation and the live watcher are
added in Milestone 4 - this lifespan intentionally does neither yet.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass

from mcp.server.fastmcp import FastMCP

from obsidian_ai.config import Settings, get_embedding_provider, get_vector_store
from obsidian_ai.indexing.pipeline import IndexPipeline
from obsidian_ai.indexing.state_store import StateStore
from obsidian_ai.logging_setup import configure_logging
from obsidian_ai.services.index_service import IndexService
from obsidian_ai.services.vault_service import VaultService


@dataclass
class AppContext:
    settings: Settings
    vault_service: VaultService
    index_service: IndexService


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
    index_service = IndexService(vector_store, embedding_provider, pipeline)
    return AppContext(settings=settings, vault_service=vault_service, index_service=index_service)


@asynccontextmanager
async def app_lifespan(server: FastMCP) -> AsyncIterator[AppContext]:
    configure_logging()
    settings = Settings()  # type: ignore[call-arg] # pydantic-settings populates required fields from .env
    yield build_app_context(settings)


mcp = FastMCP("obsidian-ai", lifespan=app_lifespan)

# Importing these registers their @mcp.tool()-decorated functions on import.
from obsidian_ai.tools import context, list_notes, read, search  # noqa: E402,F401


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
