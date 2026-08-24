"""create_note MCP tool — thin wrapper delegating to VaultService/MemoryService."""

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
def create_note(
    path: str,
    ctx: Context,
    body: str = "",
    frontmatter: dict[str, Any] | None = None,
    memory_type: str | None = None,
) -> NoteContent:
    """Create a new markdown note.

    `path` is the vault-relative path to create (must end in .md); missing folders are
    created automatically. read_note's description lists the vault's existing structure -
    put the note alongside similar ones where there is a clear match, and ask rather than
    guess when none fits.

    To store a durable fact instead of an ordinary note, pass `memory_type` (projects,
    preferences, decisions, goals or ideas) and use `path` as the title: it lands under
    _memory/{memory_type}/ with a generated filename, tagged so search can tell it apart
    from ordinary notes.
    """
    app: AppContext = ctx.request_context.lifespan_context

    def do_write() -> tuple[str, None]:
        if memory_type is not None:
            relative_path = app.memory_service.remember(
                memory_type, title=path, body=body, frontmatter_data=frontmatter
            )
        else:
            app.vault_service.create_note(path, body=body, frontmatter_data=frontmatter)
            relative_path = path
        return relative_path, None

    # The write and its reindex happen under one lock acquisition (see
    # IndexService.perform_write) so a concurrent process - e.g. another open Claude
    # Desktop chat - can't write to this same path in the gap between them.
    relative_path, _ = app.index_service.perform_write(do_write)
    logger.info(
        "create_note path=%r memory_type=%r -> %r (%d chars)",
        path,
        memory_type,
        relative_path,
        len(body),
    )
    return app.vault_service.read_note(relative_path)
