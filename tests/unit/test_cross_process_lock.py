"""CrossProcessLock: verifies actual blocking behavior, not just that it doesn't crash.

Uses two separate CrossProcessLock instances pointed at the same file - each
acquisition opens a fresh file descriptor, which is required for flock to serialize
correctly (a lock is tied to an open file description, not a thread or process), so
this also validates that detail rather than assuming it.
"""

import threading
import time
from pathlib import Path

from obsidian_ai.indexing.cross_process_lock import CrossProcessLock


def test_lock_can_be_acquired_and_released_repeatedly(tmp_path: Path):
    lock = CrossProcessLock(tmp_path / "write.lock")
    with lock:
        pass
    with lock:
        pass


def test_lock_creates_missing_parent_directories(tmp_path: Path):
    lock = CrossProcessLock(tmp_path / "nested" / "write.lock")
    with lock:
        pass
    assert (tmp_path / "nested" / "write.lock").exists()


def test_second_holder_waits_for_the_first_to_release(tmp_path: Path):
    lock_path = tmp_path / "write.lock"
    lock_a = CrossProcessLock(lock_path)
    lock_b = CrossProcessLock(lock_path)

    a_acquired = threading.Event()
    release_a = threading.Event()

    def hold_a() -> None:
        with lock_a:
            a_acquired.set()
            release_a.wait(timeout=5)

    thread_a = threading.Thread(target=hold_a)
    thread_a.start()
    assert a_acquired.wait(timeout=2), "lock_a was never acquired"

    b_acquired = threading.Event()

    def acquire_b() -> None:
        with lock_b:
            b_acquired.set()

    thread_b = threading.Thread(target=acquire_b)
    thread_b.start()

    # while A still holds the lock, B must still be waiting
    time.sleep(0.3)
    assert not b_acquired.is_set()

    release_a.set()
    thread_a.join(timeout=5)

    assert b_acquired.wait(timeout=5), "lock_b never acquired after lock_a released"
    thread_b.join(timeout=5)
