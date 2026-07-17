"""Cross-process file lock.

threading.Lock only serializes threads within one process - it does nothing across
separate OS processes. Claude Desktop spawns one obsidian-ai-server subprocess PER
OPEN CHAT that references this tool, so with more than one chat open, multiple fully
independent processes end up writing to the same LanceDB table / sqlite state store
at once. Verified experimentally: two concurrent processes each doing their own
merge_insert can both decide "this row doesn't exist yet, insert it" at nearly the
same moment, producing duplicate rows for the same note.

Wraps filelock.FileLock around the same critical sections the in-process write lock
already protects - flock(2) on macOS/Linux, LockFileEx on Windows - so this works
cross-platform instead of assuming POSIX. Default timeout=-1 means acquire() blocks
until every other holder releases, same as this project's prior raw-fcntl behavior.
"""

from __future__ import annotations

from pathlib import Path
from types import TracebackType

from filelock import FileLock


class CrossProcessLock:
    def __init__(self, lock_path: Path) -> None:
        self._lock_path = lock_path
        # preserve_lock_file: WindowsFileLock unlinks the lock file on release by
        # default (UnixFileLock never has) - keep both platforms consistent so the
        # lock file, once created, just stays put.
        self._lock = FileLock(str(lock_path), preserve_lock_file=True)

    def __enter__(self) -> CrossProcessLock:
        self._lock_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock.acquire()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        self._lock.release()
