"""search_notes MCP tool — thin wrapper delegating to IndexService."""

from __future__ import annotations

from mcp.server.fastmcp import Context

from obsidian_ai.models.chunk import SearchResult
from obsidian_ai.server import AppContext, mcp


@mcp.tool()
def search_notes(query: str, ctx: Context, limit: int = 10) -> list[SearchResult]:
    """Search the vault by meaning (semantic search), not just keywords.

    Returns matching chunks with their note path, heading trail, and any wikilinks
    found in that chunk, so results can be traced back to their source note.
    """
    app: AppContext = ctx.request_context.lifespan_context
    return app.index_service.search(query, limit=limit)
