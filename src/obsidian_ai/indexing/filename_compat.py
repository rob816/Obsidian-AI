"""Flags vault paths whose names can't survive every platform the vault syncs to.

A vault synced via Google Drive lives on macOS (nearly anything goes), Windows
(forbids " * : < > ? | \\ and names ending in a space or dot), and Android's shared
storage (same forbidden set as Windows). A name that's legal where it was created
can silently break elsewhere: Drive for Desktop *strips* forbidden characters from
the local Windows mirror (so the local name no longer matches the cloud name), and
Android sync tools refuse the file outright. This check makes the problem visible
from get_status instead of waiting for some device to choke.

Two kinds of findings:
- names containing characters in the forbidden set, or path components ending in a
  space or dot - genuinely illegal on Windows/Android;
- file stems ending in a space (e.g. "Note .md") - legal everywhere, but exactly the
  artifact Drive's character-stripping leaves behind on Windows, so worth surfacing
  as a hint that the cloud-side name may differ from the local one.
"""

from __future__ import annotations

from obsidian_ai.models.status import FilenameCompatIssue

# Forbidden in filenames on Windows and Android shared storage. Forward slash can't
# occur inside a component (it's the separator in the POSIX-style relative paths
# VaultService produces); backslash can occur in a macOS-created name and is flagged.
_FORBIDDEN_CHARS = set('"*:<>?|\\')


def check_filename_compat(relative_paths: list[str]) -> list[FilenameCompatIssue]:
    """Return one issue per offending path (POSIX-style, vault-relative)."""
    issues: list[FilenameCompatIssue] = []
    for path in relative_paths:
        problem = _problem_for(path)
        if problem is not None:
            issues.append(FilenameCompatIssue(path=path, problem=problem))
    return issues


def _problem_for(path: str) -> str | None:
    bad_chars = sorted({ch for ch in path if ch in _FORBIDDEN_CHARS})
    if bad_chars:
        chars = " ".join(bad_chars)
        return f"contains character(s) forbidden on Windows/Android: {chars}"

    components = path.split("/")
    for component in components:
        if component.endswith((" ", ".")):
            return "path component ends with a space or dot (illegal on Windows/Android)"

    filename = components[-1]
    stem, _, _extension = filename.rpartition(".")
    if stem.endswith(" "):
        return (
            "file stem ends with a space - possible artifact of Google Drive "
            "stripping a forbidden character on Windows (cloud name may differ)"
        )
    return None
