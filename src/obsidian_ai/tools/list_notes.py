"""list_notes MCP tool — thin wrapper delegating to VaultService."""

from __future__ import annotations

import logging

from mcp.server.fastmcp import Context

from obsidian_ai.models.note import NoteMetadata
from obsidian_ai.server import AppContext, mcp

logger = logging.getLogger(__name__)


@mcp.tool()
def list_notes(ctx: Context) -> list[NoteMetadata]:
    """List every markdown note in the vault by its vault-relative path."""
    app: AppContext = ctx.request_context.lifespan_context
    notes = app.vault_service.list_notes()
    logger.info("list_notes -> %d notes", len(notes))
    return notes
