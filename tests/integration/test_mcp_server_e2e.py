"""Real MCP protocol round-trip against the actual .env vault + real Ollama.

Marked requires_ollama and excluded from default `pytest` runs - this is a manual
regression check, not something CI should depend on a live Ollama instance for.

Deliberately only exercises read-only tools here - this runs against the user's
real vault, not a tmp fixture, so create_note/update_note/move_to_trash are covered
by the tmp_path-based unit/integration tests instead, never here.
"""

import pytest
from mcp.shared.memory import create_connected_server_and_client_session

from obsidian_ai.server import mcp

pytestmark = pytest.mark.requires_ollama


@pytest.mark.asyncio
async def test_tools_are_registered_and_callable():
    async with create_connected_server_and_client_session(mcp._mcp_server) as session:
        tools = await session.list_tools()
        names = {t.name for t in tools.tools}
        assert names == {
            "search_notes",
            "read_note",
            "list_notes",
            "create_note",
            "update_note",
            "move_to_trash",
            "get_status",
        }

        result = await session.call_tool("list_notes", {})
        assert result.content

        result = await session.call_tool("search_notes", {"query": "hardware policy", "limit": 3})
        assert result.content

        # Every tool here sets structured_output=False, because Claude Desktop reads the
        # `content` block and ignores structuredContent - sending both meant paying for
        # each result twice plus an unused outputSchema. Turning it back on for any one
        # tool would silently restore that cost, so assert the absence.
        assert result.structuredContent is None
        assert all(t.outputSchema is None for t in tools.tools)
