"""sqlite-backed (path, content_hash, last_indexed_at) index state.

Only job: answer "did this file's content actually change" cheaply. Deliberately does
NOT track chunk counts - delete_stale recomputes keep_below fresh from the new chunk
list every time, so there's nothing else this needs to remember.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path


class StateStore:
    def __init__(self, db_path: Path) -> None:
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS index_state (
                path TEXT PRIMARY KEY,
                content_hash TEXT NOT NULL,
                last_indexed_at TEXT NOT NULL
            )
            """
        )
        self._conn.commit()

    def get_hash(self, path: str) -> str | None:
        row = self._conn.execute(
            "SELECT content_hash FROM index_state WHERE path = ?", (path,)
        ).fetchone()
        return row[0] if row else None

    def set_hash(self, path: str, content_hash: str, indexed_at: str) -> None:
        self._conn.execute(
            """
            INSERT INTO index_state (path, content_hash, last_indexed_at)
            VALUES (?, ?, ?)
            ON CONFLICT(path) DO UPDATE SET
                content_hash = excluded.content_hash,
                last_indexed_at = excluded.last_indexed_at
            """,
            (path, content_hash, indexed_at),
        )
        self._conn.commit()

    def remove(self, path: str) -> None:
        self._conn.execute("DELETE FROM index_state WHERE path = ?", (path,))
        self._conn.commit()

    def all_paths(self) -> set[str]:
        rows = self._conn.execute("SELECT path FROM index_state").fetchall()
        return {row[0] for row in rows}

    def close(self) -> None:
        self._conn.close()
