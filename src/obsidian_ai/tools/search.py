"""search_notes MCP tool — thin wrapper delegating to IndexService."""

from __future__ import annotations

import logging

from mcp.server.fastmcp import Context

from obsidian_ai.models.chunk import SearchResult
from obsidian_ai.server import AppContext, mcp

logger = logging.getLogger(__name__)


@mcp.tool()
def search_notes(query: str, ctx: Context, limit: int = 5) -> list[SearchResult]:
    """Search the vault by meaning (semantic search), not just keywords.

    Returns matching chunks with their note path, heading trail, and any wikilinks
    found in that chunk, so results can be traced back to their source note.

    If read_note's description already lists the note you want, read it directly - this
    tool is for finding content by meaning when you don't know which note holds it.
    Raise `limit` above the default only when a question genuinely spans several notes;
    each extra result carries its full chunk text, so ten results cost roughly three
    times what five do.
    """
    app: AppContext = ctx.request_context.lifespan_context
    results = app.index_service.search(query, limit=limit)
    logger.info("search_notes query=%r limit=%d -> %d results", query, limit, len(results))
    return results
