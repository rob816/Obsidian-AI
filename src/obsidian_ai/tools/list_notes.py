"""list_notes MCP tool — thin wrapper delegating to VaultService."""

from __future__ import annotations

from mcp.server.fastmcp import Context

from obsidian_ai.models.note import NoteMetadata
from obsidian_ai.server import AppContext, mcp


@mcp.tool()
def list_notes(ctx: Context) -> list[NoteMetadata]:
    """List every markdown note in the vault by its vault-relative path."""
    app: AppContext = ctx.request_context.lifespan_context
    return app.vault_service.list_notes()
