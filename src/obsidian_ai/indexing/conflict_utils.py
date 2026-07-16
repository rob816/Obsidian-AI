"""Detects Nextcloud-style conflict-copy filenames, e.g. 'Note (conflicted copy 2026-07-17 143022).md'.

Matches on the "(conflicted copy" substring rather than an exact timestamp format,
since the precise suffix varies across Nextcloud client versions - being permissive
here is safer than silently missing a conflict copy due to a strict pattern.
"""

from __future__ import annotations

import re

_CONFLICT_COPY_RE = re.compile(r"\(conflicted copy\b", re.IGNORECASE)


def is_conflict_copy(path: str) -> bool:
    return bool(_CONFLICT_COPY_RE.search(path))
