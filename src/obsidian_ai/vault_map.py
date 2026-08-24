"""Renders a compact map of the vault's files for injection into a tool description.

Why a tool description, of all places: measured on 2026-08-24 against Claude Desktop
1.34493.1, that client discards the MCP `instructions` field entirely and does not
auto-load resources, so a tool description is the only surface that reliably reaches
the model's context before its first tool call. Putting the vault's paths there lets
Claude call read_note directly instead of searching first, measured at ~62% fewer
tokens and one fewer round trip for an "explain note X" question.

Pure string rendering with no I/O - the caller supplies the paths (see
VaultService.list_notes/list_pdfs), which keeps this trivially testable and keeps the
decision about *which* files count in one place.
"""

from __future__ import annotations

from collections import Counter

_INTRO = "Current contents of this vault ({count} indexable files, as of this session's start):"

_OUTRO = (
    "If the note you need is listed above, pass that exact path to read_note rather than "
    "calling search_notes first. Use search_notes when you need to find content by "
    "meaning, or when nothing above obviously matches."
)

_TRUNCATED_OUTRO = (
    "This vault is too large to list in full. Call list_notes for the complete set of "
    "paths, or search_notes to find content by meaning."
)


def render_vault_map(relative_paths: list[str], max_paths: int) -> str:
    """Return the map as plain text, or "" for an empty vault (nothing worth appending).

    Above max_paths the map degrades to one line per top-level folder rather than
    silently putting an unbounded path list into every chat's context.
    """
    if not relative_paths:
        return ""

    paths = sorted(relative_paths)
    intro = _INTRO.format(count=len(paths))

    if len(paths) <= max_paths:
        body = "\n".join(paths)
        outro = _OUTRO
    else:
        body = "\n".join(_summarize_folders(paths))
        outro = _TRUNCATED_OUTRO

    return f"{intro}\n\n{body}\n\n{outro}"


def _summarize_folders(paths: list[str]) -> list[str]:
    """One line per top-level folder with its file count; root-level files counted together."""
    counts: Counter[str] = Counter(path.split("/")[0] if "/" in path else "" for path in paths)
    lines = []
    for folder, count in sorted(counts.items()):
        noun = "file" if count == 1 else "files"
        if folder:
            lines.append(f"{folder}/ ({count} {noun})")
        else:
            lines.append(f"({count} {noun} at the vault root)")
    return lines
