"""Cross-process file lock.

threading.Lock only serializes threads within one process - it does nothing across
separate OS processes. Claude Desktop spawns one obsidian-ai-server subprocess PER
OPEN CHAT that references this tool, so with more than one chat open, multiple fully
independent processes end up writing to the same LanceDB table / sqlite state store
at once. Verified experimentally: two concurrent processes each doing their own
merge_insert can both decide "this row doesn't exist yet, insert it" at nearly the
same moment, producing duplicate rows for the same note.

This wraps flock(2) around the same critical sections the in-process write lock
already protects. macOS/POSIX only - fine for this project's stated scope.

Note on flock semantics: a lock is associated with an *open file description*, not a
process or thread. Re-opening the lock file fresh on every acquisition (rather than
keeping one fd open for the object's lifetime) is required for this to actually
serialize concurrent callers within the same process too, not just across processes.
"""

from __future__ import annotations

import fcntl
from pathlib import Path
from types import TracebackType
from typing import TextIO


class CrossProcessLock:
    def __init__(self, lock_path: Path) -> None:
        self._lock_path = lock_path
        self._file: TextIO | None = None

    def __enter__(self) -> CrossProcessLock:
        self._lock_path.parent.mkdir(parents=True, exist_ok=True)
        self._file = open(self._lock_path, "w")  # noqa: SIM115 - closed explicitly in __exit__
        fcntl.flock(self._file, fcntl.LOCK_EX)  # blocks until every other holder releases
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        if self._file is not None:
            fcntl.flock(self._file, fcntl.LOCK_UN)
            self._file.close()
            self._file = None
