"""read_note MCP tool — thin wrapper delegating to VaultService."""

from __future__ import annotations

import logging

from mcp.server.fastmcp import Context

from obsidian_ai.models.note import NoteContent
from obsidian_ai.server import AppContext, mcp

logger = logging.getLogger(__name__)


# structured_output=False: Claude Desktop reads the unstructured `content` block and
# ignores structuredContent, so leaving it on sent every result twice and published an
# unused outputSchema. See tools/search.py for the measurement.
@mcp.tool(structured_output=False)
def read_note(path: str, ctx: Context) -> NoteContent:
    """Read a note's full frontmatter and body content by its vault-relative path."""
    app: AppContext = ctx.request_context.lifespan_context
    logger.info("read_note path=%r", path)
    return app.vault_service.read_note(path)
