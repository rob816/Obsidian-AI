"""get_context MCP tool — thin wrapper delegating to IndexService."""

from __future__ import annotations

import logging

from mcp.server.fastmcp import Context

from obsidian_ai.models.chunk import SearchResult
from obsidian_ai.server import AppContext, mcp

logger = logging.getLogger(__name__)


@mcp.tool()
def get_context(query: str, ctx: Context, limit: int = 10) -> list[SearchResult]:
    """Retrieve the most relevant vault content to use as context for answering a
    question - the same underlying search as search_notes(), intended for the model
    to call when it needs background before responding rather than when the user
    explicitly asked to search.
    """
    app: AppContext = ctx.request_context.lifespan_context
    results = app.index_service.get_context(query, limit=limit)
    logger.info("get_context query=%r limit=%d -> %d results", query, limit, len(results))
    return results
