"""VaultWatcher exercised against a real watchdog Observer and real filesystem events.

Uses a short debounce and polls with a generous timeout rather than fixed sleeps, to
keep this fast on the common path while tolerating slower CI filesystems.
"""

import threading
import time
from pathlib import Path

import pytest

from obsidian_ai.indexing.watcher import VaultWatcher


def _wait_for(predicate, timeout: float = 2.0, interval: float = 0.02) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(interval)
    return False


class _Recorder:
    def __init__(self) -> None:
        self.changed: list[str] = []
        self.removed: list[str] = []
        self._lock = threading.Lock()

    def on_change(self, path: str) -> None:
        with self._lock:
            self.changed.append(path)

    def on_remove(self, path: str) -> None:
        with self._lock:
            self.removed.append(path)


@pytest.fixture
def watcher(tmp_path: Path):
    recorder = _Recorder()
    w = VaultWatcher(
        vault_path=tmp_path,
        on_change=recorder.on_change,
        on_remove=recorder.on_remove,
        debounce_seconds=0.1,
    )
    w.start()
    try:
        yield tmp_path, recorder
    finally:
        w.stop()


def test_creating_a_note_triggers_on_change(watcher):
    vault_path, recorder = watcher
    (vault_path / "new.md").write_text("# New")

    assert _wait_for(lambda: "new.md" in recorder.changed)


def test_rapid_edits_coalesce_into_a_single_call(watcher):
    vault_path, recorder = watcher
    note = vault_path / "edited.md"
    for i in range(5):
        note.write_text(f"revision {i}")
        time.sleep(0.02)  # well within the 0.1s debounce window

    assert _wait_for(lambda: "edited.md" in recorder.changed)
    time.sleep(0.3)  # give any spurious extra fire a chance to show up
    assert recorder.changed.count("edited.md") == 1


def test_deleting_a_note_triggers_on_remove(watcher):
    vault_path, recorder = watcher
    note = vault_path / "temp.md"
    note.write_text("temporary")
    assert _wait_for(lambda: "temp.md" in recorder.changed)

    note.unlink()
    assert _wait_for(lambda: "temp.md" in recorder.removed)


def test_hidden_folder_is_ignored(watcher):
    vault_path, recorder = watcher
    hidden_dir = vault_path / ".trash"
    hidden_dir.mkdir()
    (hidden_dir / "deleted.md").write_text("gone")

    # nothing should ever show up for this path - wait long enough to be confident
    time.sleep(0.3)
    assert recorder.changed == []


def test_non_markdown_file_is_ignored(watcher):
    vault_path, recorder = watcher
    (vault_path / "image.png").write_bytes(b"\x89PNG")

    time.sleep(0.3)
    assert recorder.changed == []
