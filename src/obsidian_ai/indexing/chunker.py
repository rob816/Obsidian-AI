"""Markdown-aware chunking: headings, atomic code/tables, wikilinks, frontmatter split out.

Frontmatter is expected to already be stripped by the caller (via frontmatter_utils) —
this module only ever sees the markdown body. Chunk size is measured in words, used as a
cheap proxy for tokens (no tokenizer dependency); exact thresholds are expected to be
tuned once real vault content has been indexed.
"""

from __future__ import annotations

import re

from obsidian_ai.models.chunk import Chunk

DEFAULT_TARGET_WORDS = 450
DEFAULT_OVERLAP_WORDS = 60

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)")
_FENCE_RE = re.compile(r"^(```+|~~~+)")
_WIKILINK_RE = re.compile(r"\[\[([^\[\]]+)\]\]")


def extract_links(text: str) -> list[str]:
    """Extract [[wikilink]] targets, stripping `#heading`/`|alias` suffixes."""
    targets = []
    for raw in _WIKILINK_RE.findall(text):
        target = raw.split("|", 1)[0].split("#", 1)[0].strip()
        if target:
            targets.append(target)
    return targets


def _word_count(text: str) -> int:
    return len(text.split())


def chunk(
    body: str,
    target_words: int = DEFAULT_TARGET_WORDS,
    overlap_words: int = DEFAULT_OVERLAP_WORDS,
) -> list[Chunk]:
    lines = body.splitlines()
    heading_stack: list[tuple[int, str]] = []
    chunks: list[Chunk] = []
    buffer_lines: list[str] = []
    buffer_words = 0

    def heading_trail() -> list[str]:
        return [title for _, title in heading_stack]

    def flush(carry_overlap: bool) -> None:
        nonlocal buffer_lines, buffer_words
        text = "\n".join(buffer_lines).strip("\n")
        if text.strip():
            chunks.append(
                Chunk(text=text, heading_trail=heading_trail(), links=extract_links(text))
            )
        if carry_overlap and buffer_lines:
            words = text.split()
            tail = words[-overlap_words:] if len(words) > overlap_words else words
            buffer_lines = [" ".join(tail)] if tail else []
            buffer_words = len(tail)
        else:
            buffer_lines = []
            buffer_words = 0

    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]

        fence_match = _FENCE_RE.match(line.strip())
        if fence_match:
            fence = fence_match.group(1)
            block_lines = [line]
            i += 1
            while i < n and not lines[i].strip().startswith(fence[0]):
                block_lines.append(lines[i])
                i += 1
            if i < n:
                block_lines.append(lines[i])  # closing fence
                i += 1
            block_text = "\n".join(block_lines)
            if buffer_words + _word_count(block_text) > target_words and buffer_lines:
                flush(carry_overlap=True)
            buffer_lines.extend(block_lines)
            buffer_words += _word_count(block_text)
            continue

        heading_match = _HEADING_RE.match(line)
        if heading_match:
            if buffer_lines:
                flush(carry_overlap=False)
            level = len(heading_match.group(1))
            title = heading_match.group(2).strip()
            while heading_stack and heading_stack[-1][0] >= level:
                heading_stack.pop()
            heading_stack.append((level, title))
            buffer_lines.append(line)
            buffer_words += _word_count(line)
            i += 1
            continue

        if line.strip().startswith("|"):
            table_lines = []
            while i < n and lines[i].strip().startswith("|"):
                table_lines.append(lines[i])
                i += 1
            table_text = "\n".join(table_lines)
            if buffer_words + _word_count(table_text) > target_words and buffer_lines:
                flush(carry_overlap=True)
            buffer_lines.extend(table_lines)
            buffer_words += _word_count(table_text)
            continue

        buffer_lines.append(line)
        buffer_words += _word_count(line)
        i += 1

        if buffer_words >= target_words and line.strip() == "":
            flush(carry_overlap=True)

    flush(carry_overlap=False)
    return chunks
