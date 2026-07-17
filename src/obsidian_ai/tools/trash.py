"""move_to_trash MCP tool — recoverable soft-delete via Obsidian's own .trash/ convention.

There is still no true delete tool: nothing this server does is ever destructive.
"""

from __future__ import annotations

import logging

from mcp.server.fastmcp import Context

from obsidian_ai.server import AppContext, mcp

logger = logging.getLogger(__name__)


@mcp.tool()
def move_to_trash(path: str, ctx: Context) -> str:
    """Move a note or folder (and everything inside it) to .trash/, instead of
    deleting it.

    This is a mutating tool - the client should confirm with the user before running
    it. Nothing is permanently destroyed: content lands in the same .trash/ folder
    Obsidian's own "delete" action uses, so it can be recovered from within Obsidian
    afterward. Trashed content is removed from search results immediately, since
    .trash/ is excluded from indexing the same way Obsidian's other hidden folders
    are.

    Returns the new path the content was moved to.
    """
    app: AppContext = ctx.request_context.lifespan_context
    affected_paths = app.vault_service.paths_under(path)
    new_path = app.vault_service.move_to_trash(path)
    for affected in affected_paths:
        app.index_service.delete_path(affected)
    logger.info(
        "move_to_trash path=%r -> %r (%d indexed entries cleared)",
        path,
        new_path,
        len(affected_paths),
    )
    return new_path
