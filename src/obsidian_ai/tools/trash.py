"""move_to_trash MCP tool — recoverable soft-delete via Obsidian's own .trash/ convention.

There is still no true delete tool: nothing this server does is ever destructive.
"""

from __future__ import annotations

import logging

from mcp.server.fastmcp import Context

from obsidian_ai.server import AppContext, mcp

logger = logging.getLogger(__name__)


# structured_output=False: Claude Desktop reads the unstructured `content` block and
# ignores structuredContent, so leaving it on sent every result twice and published an
# unused outputSchema. See tools/search.py for the measurement.
@mcp.tool(structured_output=False)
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

    def do_write() -> tuple[str, list[str]]:
        affected_paths = app.vault_service.paths_under(path)
        new_path = app.vault_service.move_to_trash(path)
        return new_path, affected_paths

    # Scanning affected paths, moving, and clearing the index all happen under one
    # lock acquisition (see IndexService.perform_delete), so a concurrent process
    # can't write something new into this path between the scan and the move.
    new_path, affected_paths = app.index_service.perform_delete(do_write)
    logger.info(
        "move_to_trash path=%r -> %r (%d indexed entries cleared)",
        path,
        new_path,
        len(affected_paths),
    )
    return new_path
