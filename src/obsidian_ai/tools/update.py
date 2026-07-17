"""update_note MCP tool — the only sensitive tool; relies on the client's native approval prompt."""

from __future__ import annotations

import logging
from typing import Any

from mcp.server.fastmcp import Context

from obsidian_ai.models.note import NoteContent
from obsidian_ai.server import AppContext, mcp

logger = logging.getLogger(__name__)


@mcp.tool()
def update_note(
    path: str,
    ctx: Context,
    frontmatter_updates: dict[str, Any] | None = None,
    body: str | None = None,
) -> NoteContent:
    """Update an existing note's frontmatter and/or body.

    This is the only tool in this server that modifies existing vault content, and
    the client should confirm with the user before running it. Untouched frontmatter
    keys are preserved as-is; note that hand-written YAML comments in the
    frontmatter block do not survive this round-trip (a known limitation).
    """
    app: AppContext = ctx.request_context.lifespan_context
    result = app.vault_service.update_note(path, frontmatter_updates=frontmatter_updates, body=body)
    app.index_service.reindex_path(path)
    logger.info(
        "update_note path=%r frontmatter_keys=%s body_replaced=%s",
        path,
        sorted(frontmatter_updates) if frontmatter_updates else [],
        body is not None,
    )
    return result
