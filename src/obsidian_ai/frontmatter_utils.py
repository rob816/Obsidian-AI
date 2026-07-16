"""Safe partial-key-update helpers around python-frontmatter.

Known limitation (accepted for v1, see the plan's Risks section): PyYAML does not
preserve comments or blank lines inside the YAML frontmatter block on round-trip. Key
order IS preserved as long as callers always pass ``sort_keys=False`` through the
helpers below — never call ``frontmatter.dumps`` directly elsewhere in this codebase.
"""

from __future__ import annotations

from typing import Any

import frontmatter


def load_text(text: str) -> frontmatter.Post:
    """Parse frontmatter + body from raw file text."""
    return frontmatter.loads(text)


def update_keys(post: frontmatter.Post, updates: dict[str, Any]) -> frontmatter.Post:
    """Apply a partial update to a post's metadata, leaving untouched keys/order alone."""
    for key, value in updates.items():
        post[key] = value
    return post


def dumps(post: frontmatter.Post) -> str:
    """Serialize a post back to text, preserving key order (never key-sorted)."""
    return frontmatter.dumps(post, sort_keys=False)
