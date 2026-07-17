"""The key test for the 5->3 chunk stale-cleanup algorithm, using fakes (no real LanceDB/Ollama)."""

from pathlib import Path

from obsidian_ai.indexing.pipeline import IndexPipeline, ReindexOutcome
from obsidian_ai.indexing.state_store import StateStore
from obsidian_ai.services.vault_service import VaultService
from tests.fixtures.fake_embedding_provider import FakeEmbeddingProvider
from tests.fixtures.fake_vector_store import FakeVectorStore


def _make_pipeline(vault_path: Path, state_db_path: Path) -> tuple[IndexPipeline, FakeVectorStore]:
    vector_store = FakeVectorStore()
    pipeline = IndexPipeline(
        vault_path=vault_path,
        vault_service=VaultService(vault_path),
        embedding_provider=FakeEmbeddingProvider(),
        vector_store=vector_store,
        state_store=StateStore(state_db_path),
    )
    return pipeline, vector_store


def test_shrinking_file_removes_orphaned_chunks(tmp_path: Path):
    vault = tmp_path / "vault"
    vault.mkdir()
    note = vault / "note.md"

    # 5 h2 sections -> 5 chunks
    note.write_text("\n\n".join(f"## Section {i}\n\nContent {i}." for i in range(5)))

    pipeline, store = _make_pipeline(vault, tmp_path / "state.db")
    pipeline.reindex_path("note.md")
    assert sorted(r.chunk_index for r in store.records.values() if r.path == "note.md") == [
        0,
        1,
        2,
        3,
        4,
    ]

    # shrink to 3 sections
    note.write_text("\n\n".join(f"## Section {i}\n\nNew content {i}." for i in range(3)))
    pipeline.reindex_path("note.md")

    remaining = sorted(r.chunk_index for r in store.records.values() if r.path == "note.md")
    assert remaining == [0, 1, 2]


def test_unchanged_file_is_not_reindexed(tmp_path: Path):
    vault = tmp_path / "vault"
    vault.mkdir()
    note = vault / "note.md"
    note.write_text("## Only Section\n\nSome content.")

    pipeline, store = _make_pipeline(vault, tmp_path / "state.db")
    assert pipeline.reindex_path("note.md") is ReindexOutcome.INDEXED
    assert pipeline.reindex_path("note.md") is ReindexOutcome.UNCHANGED


def test_delete_path_removes_all_chunks(tmp_path: Path):
    vault = tmp_path / "vault"
    vault.mkdir()
    note = vault / "note.md"
    note.write_text("## A\n\nText.\n\n## B\n\nMore text.")

    pipeline, store = _make_pipeline(vault, tmp_path / "state.db")
    pipeline.reindex_path("note.md")
    assert any(r.path == "note.md" for r in store.records.values())

    pipeline.delete_path("note.md")
    assert not any(r.path == "note.md" for r in store.records.values())


def test_reconcile_full_vault_indexes_all_and_removes_deleted(tmp_path: Path):
    vault = tmp_path / "vault"
    vault.mkdir()
    (vault / "a.md").write_text("# A\n\nContent A.")
    (vault / "b.md").write_text("# B\n\nContent B.")

    pipeline, store = _make_pipeline(vault, tmp_path / "state.db")
    report = pipeline.reconcile_full_vault()
    assert set(report.indexed) == {"a.md", "b.md"}

    # second reconcile with nothing changed
    report2 = pipeline.reconcile_full_vault()
    assert report2.indexed == []
    assert set(report2.unchanged) == {"a.md", "b.md"}

    # delete b.md from disk, reconcile again
    (vault / "b.md").unlink()
    report3 = pipeline.reconcile_full_vault()
    assert report3.deleted == ["b.md"]
    assert not any(r.path == "b.md" for r in store.records.values())
