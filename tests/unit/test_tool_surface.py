"""Pins the shape of the tool surface, which is pure token cost in every single chat.

Nothing else in the suite notices if a tool quietly regains an outputSchema or if a
duplicate tool reappears: both keep every test green while making each conversation more
expensive. These assertions need no Ollama and no vault, so unlike the e2e test they
actually run by default.
"""

from __future__ import annotations

import asyncio
import json

from obsidian_ai.server import mcp

EXPECTED_TOOLS = {
    "search_notes",
    "read_note",
    "list_notes",
    "create_note",
    "update_note",
    "move_to_trash",
    "get_status",
}

# Headroom over the ~1,100 chars the seven descriptions currently occupy, excluding the
# vault map (installed by the lifespan, which does not run here). Not a style rule - a
# tripwire for a docstring growing into every conversation unnoticed.
MAX_DESCRIPTION_CHARS = 4_000


def _tools():
    return asyncio.run(mcp.list_tools())


def test_expected_tools_are_registered():
    assert {t.name for t in _tools()} == EXPECTED_TOOLS


def test_get_context_is_gone():
    """It was byte-identical to search_notes and cost ~412 tokens per chat to offer."""
    assert "get_context" not in {t.name for t in _tools()}


def test_no_tool_publishes_an_output_schema():
    """Claude Desktop ignores structuredContent, so a schema is paid for and never read."""
    offenders = [t.name for t in _tools() if t.outputSchema is not None]
    assert offenders == [], f"structured output crept back into: {offenders}"


def test_descriptions_stay_within_budget():
    total = sum(len(t.description or "") for t in _tools())
    assert total <= MAX_DESCRIPTION_CHARS, f"tool descriptions grew to {total} chars"


def test_input_schemas_are_still_present():
    """The saving must come from output schemas only - input schemas are load-bearing."""
    for tool in _tools():
        assert tool.inputSchema, f"{tool.name} lost its input schema"
        assert json.dumps(tool.inputSchema)
