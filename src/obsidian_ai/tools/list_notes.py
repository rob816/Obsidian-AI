"""list_notes MCP tool — thin wrapper delegating to VaultService."""

from __future__ import annotations

import logging

from mcp.server.fastmcp import Context

from obsidian_ai.server import AppContext, mcp

logger = logging.getLogger(__name__)


# structured_output=False: Claude Desktop reads the unstructured `content` block and
# ignores structuredContent, so leaving it on sent every result twice and published an
# unused outputSchema. See tools/search.py for the measurement.
@mcp.tool(structured_output=False)
def list_notes(ctx: Context) -> list[str]:
    """List every markdown note in the vault by its vault-relative path."""
    app: AppContext = ctx.request_context.lifespan_context
    notes = app.vault_service.list_notes()
    logger.info("list_notes -> %d notes", len(notes))
    # Plain paths, not NoteMetadata objects: the wrapper serialized as [{"path": "..."}]
    # and NoteMetadata carries exactly one field, so the keys were repeated per note.
    return [note.path for note in notes]
