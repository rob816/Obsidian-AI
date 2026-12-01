"""Best-effort Google Drive for Desktop sync status for get_status.

Google Drive for Desktop exposes no public API or CLI for per-file sync state. This
reads its local (undocumented) Mirror-mode SQLite database instead - the same kind of
artifact tools like DriveFS-Sleuth parse for forensics. Since Google can change this
schema without notice, every failure mode here (missing file, locked file, unexpected
schema, anything) must degrade to "unavailable" rather than propagate - this is a
diagnostic nicety, never a load-bearing dependency.
"""

from __future__ import annotations

import os
import platform
import sqlite3
from pathlib import Path

from obsidian_ai.models.status import DriveSyncStatus

# A sync root's parent_local_stable_id is a negative id rather than a real item. It's
# not a fixed value: -1 on some installs, -4 on a Mac whose root_config row has id 4
# (apparently the negated root_config id). Treat any negative parent as "reached the
# root" instead of pinning one value, or every path walk fails and nothing matches.


def _drivefs_root() -> Path | None:
    system = platform.system()
    if system == "Windows":
        local_app_data = os.environ.get("LOCALAPPDATA")
        return Path(local_app_data) / "Google" / "DriveFS" if local_app_data else None
    if system == "Darwin":
        return Path.home() / "Library" / "Application Support" / "Google" / "DriveFS"
    return None  # not officially supported on Linux


def _candidate_dbs() -> list[Path]:
    root = _drivefs_root()
    if root is None or not root.is_dir():
        return []
    return sorted(root.glob("*/mirror_sqlite.db"))


def _load_items(db_path: Path) -> dict[int, tuple[int, str, str, str]]:
    """local_stable_id -> (parent_local_stable_id, local_filename, local_md5, cloud_md5)."""
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        cur = con.cursor()
        cur.execute(
            "SELECT local_stable_id, parent_local_stable_id, local_filename, "
            "local_md5_checksum, cloud_md5_checksum FROM mirror_item"
        )
        return {
            row[0]: (row[1], row[2] or "", row[3] or "", row[4] or "") for row in cur.fetchall()
        }
    finally:
        con.close()


def _relative_path_from_root(
    stable_id: int, items: dict[int, tuple[int, str, str, str]]
) -> str | None:
    parts: list[str] = []
    seen: set[int] = set()
    current = stable_id
    while current >= 0:
        if current in seen:
            return None  # cycle - undocumented data, never trust it blindly
        seen.add(current)
        row = items.get(current)
        if row is None:
            return None
        parent, filename, _, _ = row
        if filename:
            parts.append(filename)
        current = parent
    return "/".join(reversed(parts))


def check_drive_sync_status(vault_path: Path, relative_paths: list[str]) -> DriveSyncStatus:
    """Best-effort: compares each vault file's local vs. cloud checksum as recorded by
    Google Drive for Desktop. Matches DB entries to vault files by relative-path suffix
    rather than resolving Drive's mirror root to an absolute path (which isn't stored
    as a plain path in this schema) - safe because a multi-segment relative path
    (e.g. "Obsidian Vaults/Personal/Welcome.md") is effectively unique.
    """
    try:
        dbs = _candidate_dbs()
        if not dbs:
            return DriveSyncStatus(available=False, error="Google Drive for Desktop not detected")

        vault_str = str(vault_path.resolve()).replace("\\", "/").lower()

        for db_path in dbs:
            items = _load_items(db_path)

            by_relpath: dict[str, tuple[str, str]] = {}
            for stable_id, (_, filename, local_md5, cloud_md5) in items.items():
                if not filename or not (local_md5 or cloud_md5):
                    continue  # directories/root carry no checksum - not a file entry
                rel = _relative_path_from_root(stable_id, items)
                if rel:
                    by_relpath[rel.lower()] = (local_md5, cloud_md5)

            synced = pending = unknown = 0
            matched_any = False
            for rel_path in relative_paths:
                target_suffix = f"{vault_str}/{rel_path.lower()}"
                hit = next((v for k, v in by_relpath.items() if target_suffix.endswith(k)), None)
                if hit is None:
                    unknown += 1
                    continue
                matched_any = True
                local_md5, cloud_md5 = hit
                if local_md5 and cloud_md5 and local_md5 == cloud_md5:
                    synced += 1
                else:
                    pending += 1

            if matched_any:
                return DriveSyncStatus(
                    available=True,
                    synced_count=synced,
                    pending_count=pending,
                    unknown_count=unknown,
                )

        return DriveSyncStatus(
            available=False, error="vault not found under a detected Google Drive account"
        )
    except Exception as exc:  # noqa: BLE001 - undocumented external state, must never raise
        return DriveSyncStatus(available=False, error=f"{type(exc).__name__}: {exc}")
