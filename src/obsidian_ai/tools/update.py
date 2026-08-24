"""update_note MCP tool — the only sensitive tool; relies on the client's native approval prompt."""

from __future__ import annotations

import logging
from typing import Any

from mcp.server.fastmcp import Context

from obsidian_ai.models.note import NoteContent
from obsidian_ai.server import AppContext, mcp

logger = logging.getLogger(__name__)


# structured_output=False: Claude Desktop reads the unstructured `content` block and
# ignores structuredContent, so leaving it on sent every result twice and published an
# unused outputSchema. See tools/search.py for the measurement.
@mcp.tool(structured_output=False)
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

    def do_write() -> tuple[str, NoteContent]:
        result = app.vault_service.update_note(
            path, frontmatter_updates=frontmatter_updates, body=body
        )
        return path, result

    # The read-modify-write and its reindex happen under one lock acquisition (see
    # IndexService.perform_write), closing the classic lost-update race: two
    # concurrent processes both reading the old content, both applying their own
    # edit, and one silently clobbering the other's write.
    _, result = app.index_service.perform_write(do_write)
    logger.info(
        "update_note path=%r frontmatter_keys=%s body_replaced=%s",
        path,
        sorted(frontmatter_updates) if frontmatter_updates else [],
        body is not None,
    )
    return result
