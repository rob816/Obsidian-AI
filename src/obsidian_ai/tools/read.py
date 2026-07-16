"""read_note MCP tool — thin wrapper delegating to VaultService."""

from __future__ import annotations

from mcp.server.fastmcp import Context

from obsidian_ai.models.note import NoteContent
from obsidian_ai.server import AppContext, mcp


@mcp.tool()
def read_note(path: str, ctx: Context) -> NoteContent:
    """Read a note's full frontmatter and body content by its vault-relative path."""
    app: AppContext = ctx.request_context.lifespan_context
    return app.vault_service.read_note(path)
