"""watchdog Observer + hand-rolled trailing debounce. Filters to *.md/*.pdf; ignores
dotfiles/hidden folders and non-indexable files.

Debounce design: rather than trying to interpret watchdog's specific event stream
(created/modified/deleted/moved) per path, every event just (re)schedules a timer for
that path. When the timer finally fires, we check the file's *current* state on disk
and react to that - not to whichever event happened to trigger the timer. This
coalesces the multiple rapid events editors/sync clients fire per save, and handles
rapid delete+recreate pairs (common with sync clients) for free, since only the final
state at fire time matters.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from pathlib import Path

from watchdog.events import FileSystemEvent, FileSystemEventHandler
from watchdog.observers import Observer

logger = logging.getLogger(__name__)

INDEXABLE_SUFFIXES = {".md", ".pdf"}


def is_hidden_path(relative_parts: tuple[str, ...]) -> bool:
    return any(part.startswith(".") for part in relative_parts)


def is_indexable(path: Path) -> bool:
    return path.suffix.lower() in INDEXABLE_SUFFIXES


class VaultWatcher:
    def __init__(
        self,
        vault_path: Path,
        on_change: Callable[[str], object],
        on_remove: Callable[[str], object],
        debounce_seconds: float = 0.4,
    ) -> None:
        self.vault_path = vault_path
        self.on_change = on_change
        self.on_remove = on_remove
        self.debounce_seconds = debounce_seconds
        self._timers: dict[str, threading.Timer] = {}
        self._lock = threading.Lock()
        self._observer = Observer()

    def start(self) -> None:
        handler = _Handler(self)
        self._observer.schedule(handler, str(self.vault_path), recursive=True)
        self._observer.start()

    def stop(self) -> None:
        self._observer.stop()
        self._observer.join()
        with self._lock:
            for timer in self._timers.values():
                timer.cancel()
            self._timers.clear()

    def _schedule(self, full_path: Path) -> None:
        try:
            relative = full_path.relative_to(self.vault_path)
        except ValueError:
            return  # not under the vault root (shouldn't happen, but be defensive)
        if is_hidden_path(relative.parts) or not is_indexable(full_path):
            return

        relative_posix = relative.as_posix()
        with self._lock:
            existing = self._timers.get(relative_posix)
            if existing is not None:
                existing.cancel()
            timer = threading.Timer(
                self.debounce_seconds, self._fire, args=[full_path, relative_posix]
            )
            timer.daemon = True
            self._timers[relative_posix] = timer
            timer.start()

    def _fire(self, full_path: Path, relative_posix: str) -> None:
        # Deliberately no INFO log here - this fires for both genuine external edits
        # and the watcher's own redundant detection of a write a tool already made
        # (see IndexService's self-write suppression). Logging meaningfully only
        # where that distinction is known avoids printing a "detected" line for
        # every write regardless of whether anything actually happens as a result.
        with self._lock:
            self._timers.pop(relative_posix, None)
        try:
            if full_path.is_file():
                self.on_change(relative_posix)
            else:
                self.on_remove(relative_posix)
        except Exception:
            logger.exception("failed to process vault change for %s", relative_posix)


class _Handler(FileSystemEventHandler):
    def __init__(self, watcher: VaultWatcher) -> None:
        self._watcher = watcher

    def on_created(self, event: FileSystemEvent) -> None:
        if not event.is_directory:
            self._watcher._schedule(Path(str(event.src_path)))

    def on_modified(self, event: FileSystemEvent) -> None:
        if not event.is_directory:
            self._watcher._schedule(Path(str(event.src_path)))

    def on_deleted(self, event: FileSystemEvent) -> None:
        if not event.is_directory:
            self._watcher._schedule(Path(str(event.src_path)))

    def on_moved(self, event: FileSystemEvent) -> None:
        if not event.is_directory:
            self._watcher._schedule(Path(str(event.src_path)))
            self._watcher._schedule(Path(str(event.dest_path)))
