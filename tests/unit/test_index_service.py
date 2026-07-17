"""IndexService's self-write suppression: the watcher independently notices a write a
tool already made and would otherwise redundantly reindex/log it a second time.
"""

from pathlib import Path

import obsidian_ai.services.index_service as index_service_module
from obsidian_ai.indexing.pipeline import ReconcileReport, ReindexOutcome
from obsidian_ai.services.index_service import IndexService
from tests.fixtures.fake_embedding_provider import FakeEmbeddingProvider
from tests.fixtures.fake_vector_store import FakeVectorStore


class _CountingPipeline:
    def __init__(self) -> None:
        self.reindex_calls: list[str] = []
        self.delete_calls: list[str] = []
        self.reconcile_calls = 0

    def reindex_path(self, relative_path: str) -> ReindexOutcome:
        self.reindex_calls.append(relative_path)
        return ReindexOutcome.INDEXED

    def delete_path(self, relative_path: str) -> None:
        self.delete_calls.append(relative_path)

    def reconcile_full_vault(self) -> ReconcileReport:
        self.reconcile_calls += 1
        return ReconcileReport(indexed=["a.md"], unchanged=["b.md", "c.md"])


def _make_service(tmp_path: Path) -> tuple[IndexService, _CountingPipeline]:
    pipeline = _CountingPipeline()
    service = IndexService(
        vector_store=FakeVectorStore(),
        embedding_provider=FakeEmbeddingProvider(),
        pipeline=pipeline,  # type: ignore[arg-type]
        write_lock_path=tmp_path / "write.lock",
    )
    return service, pipeline


def test_watcher_change_is_suppressed_right_after_a_tool_write(tmp_path: Path):
    service, pipeline = _make_service(tmp_path)
    service.reindex_path("note.md")  # simulates create_note/update_note's own call
    assert pipeline.reindex_calls == ["note.md"]

    service._handle_watcher_change("note.md")  # watcher independently notices the write
    assert pipeline.reindex_calls == ["note.md"]  # not called a second time


def test_watcher_change_for_a_different_path_is_not_suppressed(tmp_path: Path):
    service, pipeline = _make_service(tmp_path)
    service.reindex_path("a.md")
    service._handle_watcher_change("b.md")
    assert pipeline.reindex_calls == ["a.md", "b.md"]


def test_repeated_watcher_fires_all_stay_suppressed_within_the_window(tmp_path: Path):
    """The marker must not be consumed on first suppression - the watcher genuinely
    fires more than once for a single write in practice, and every one of those
    needs to keep seeing 'already known about', not just the first."""
    service, pipeline = _make_service(tmp_path)
    service.reindex_path("note.md")

    service._handle_watcher_change("note.md")
    service._handle_watcher_change("note.md")
    service._handle_watcher_change("note.md")

    assert pipeline.reindex_calls == ["note.md"]


def test_watcher_remove_is_suppressed_right_after_a_tool_delete(tmp_path: Path):
    service, pipeline = _make_service(tmp_path)
    service.delete_path("note.md")  # simulates move_to_trash's own call
    assert pipeline.delete_calls == ["note.md"]

    service._handle_watcher_remove("note.md")
    assert pipeline.delete_calls == ["note.md"]


def test_watcher_change_after_the_suppression_window_is_not_suppressed(tmp_path: Path, monkeypatch):
    service, pipeline = _make_service(tmp_path)
    service.reindex_path("note.md")

    real_monotonic = index_service_module.time.monotonic
    future = real_monotonic() + index_service_module.SELF_WRITE_SUPPRESS_SECONDS + 1
    monkeypatch.setattr(index_service_module.time, "monotonic", lambda: future)

    service._handle_watcher_change("note.md")
    assert pipeline.reindex_calls == ["note.md", "note.md"]


def test_perform_write_runs_write_fn_then_reindexes_its_returned_path(tmp_path: Path):
    service, pipeline = _make_service(tmp_path)

    def do_write():
        return "note.md", "some result"

    relative_path, result = service.perform_write(do_write)

    assert relative_path == "note.md"
    assert result == "some result"
    assert pipeline.reindex_calls == ["note.md"]


def test_perform_write_does_not_deadlock_on_repeated_calls(tmp_path: Path):
    """Regression guard: perform_write must call pipeline.reindex_path() directly,
    never self.reindex_path()/self.delete_path() (which would re-acquire the same
    cross-process lock via a fresh file descriptor and block forever)."""
    service, pipeline = _make_service(tmp_path)

    for i in range(3):
        service.perform_write(lambda i=i: (f"note-{i}.md", None))

    assert pipeline.reindex_calls == ["note-0.md", "note-1.md", "note-2.md"]


def test_perform_delete_runs_write_fn_then_clears_all_affected_paths(tmp_path: Path):
    service, pipeline = _make_service(tmp_path)

    def do_write():
        return ".trash/Folder", ["Folder/a.md", "Folder/b.md"]

    new_path, affected = service.perform_delete(do_write)

    assert new_path == ".trash/Folder"
    assert affected == ["Folder/a.md", "Folder/b.md"]
    assert pipeline.delete_calls == ["Folder/a.md", "Folder/b.md"]


def test_perform_delete_does_not_deadlock_on_repeated_calls(tmp_path: Path):
    service, pipeline = _make_service(tmp_path)

    for i in range(3):
        service.perform_delete(lambda i=i: (f".trash/note-{i}.md", [f"note-{i}.md"]))

    assert pipeline.delete_calls == ["note-0.md", "note-1.md", "note-2.md"]


def test_watcher_running_reflects_start_stop(tmp_path: Path):
    service, _ = _make_service(tmp_path)
    assert service.watcher_running is False

    service.start_watcher(tmp_path, debounce_seconds=0.01)
    assert service.watcher_running is True

    service.stop_watcher()
    assert service.watcher_running is False


def test_last_reconciliation_is_none_before_first_run(tmp_path: Path):
    service, _ = _make_service(tmp_path)
    assert service.last_reconciliation is None


def test_reconcile_full_vault_records_a_summary(tmp_path: Path):
    service, pipeline = _make_service(tmp_path)

    service.reconcile_full_vault()

    assert pipeline.reconcile_calls == 1
    summary = service.last_reconciliation
    assert summary is not None
    assert (
        summary.indexed,
        summary.unchanged,
        summary.skipped,
        summary.deleted,
        summary.errors,
    ) == (
        1,
        2,
        0,
        0,
        0,
    )
    assert summary.completed_at  # non-empty ISO timestamp
