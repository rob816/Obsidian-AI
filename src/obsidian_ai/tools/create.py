"""create_note MCP tool — thin wrapper delegating to VaultService/MemoryService."""

from __future__ import annotations

import logging
from typing import Any

from mcp.server.fastmcp import Context

from obsidian_ai.models.note import NoteContent
from obsidian_ai.server import AppContext, mcp

logger = logging.getLogger(__name__)


@mcp.tool()
def create_note(
    path: str,
    ctx: Context,
    body: str = "",
    frontmatter: dict[str, Any] | None = None,
    memory_type: str | None = None,
) -> NoteContent:
    """Create a new markdown note.

    For an ordinary note, `path` is the vault-relative path to create (must end in
    .md), including whichever folder it belongs in - any missing folders are
    created automatically. Before deciding where to put a new note, prefer calling
    list_notes() to see the vault's existing folder structure and place the note
    alongside similar existing notes when a clear match exists; if it's genuinely
    unclear which folder fits (or none of the existing folders seem right), ask the
    user rather than guessing.

    To store a durable fact for long-term memory instead of an ordinary note, pass
    `memory_type` (one of: projects, preferences, decisions, goals, ideas) and use
    `path` as the note's title - it will be created under _memory/{memory_type}/
    with an auto-generated filename, tagged so it can be retrieved/prioritized
    separately from ordinary notes via search.
    """
    app: AppContext = ctx.request_context.lifespan_context

    def do_write() -> tuple[str, None]:
        if memory_type is not None:
            relative_path = app.memory_service.remember(
                memory_type, title=path, body=body, frontmatter_data=frontmatter
            )
        else:
            app.vault_service.create_note(path, body=body, frontmatter_data=frontmatter)
            relative_path = path
        return relative_path, None

    # The write and its reindex happen under one lock acquisition (see
    # IndexService.perform_write) so a concurrent process - e.g. another open Claude
    # Desktop chat - can't write to this same path in the gap between them.
    relative_path, _ = app.index_service.perform_write(do_write)
    logger.info(
        "create_note path=%r memory_type=%r -> %r (%d chars)",
        path,
        memory_type,
        relative_path,
        len(body),
    )
    return app.vault_service.read_note(relative_path)
