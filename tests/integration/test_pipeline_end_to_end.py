"""IndexPipeline.reconcile_full_vault() against the real sample_vault fixtures, with a
real tmp LanceDB but fake (deterministic) embeddings — no live Ollama required.
"""

from pathlib import Path

from obsidian_ai.indexing.pipeline import IndexPipeline
from obsidian_ai.indexing.state_store import StateStore
from obsidian_ai.services.vault_service import VaultService
from obsidian_ai.vectorstore.lancedb_store import LanceDBVectorStore
from tests.fixtures.fake_embedding_provider import FakeEmbeddingProvider
from tests.fixtures.pdf_helpers import make_digital_pdf, make_scanned_pdf

FIXTURES = Path(__file__).parent.parent / "fixtures" / "sample_vault"


def _make_pipeline(vault_path: Path, tmp_path: Path) -> IndexPipeline:
    return IndexPipeline(
        vault_path=vault_path,
        vault_service=VaultService(vault_path),
        embedding_provider=FakeEmbeddingProvider(dimension=8),
        vector_store=LanceDBVectorStore(tmp_path / "db", dimension=8),
        state_store=StateStore(tmp_path / "state.db"),
    )


def test_reconcile_indexes_the_real_sample_vault(tmp_path: Path):
    pipeline = _make_pipeline(FIXTURES, tmp_path)
    report = pipeline.reconcile_full_vault()

    assert not report.errors
    assert "headings.md" in report.indexed
    assert "Projects/Project A.md" in report.indexed
    assert "Robin's Notes.md" in report.indexed
    # frontmatter-only and empty notes produce zero chunks but must not error
    assert "frontmatter_only.md" in report.indexed
    assert "empty.md" in report.indexed


def test_reconcile_is_idempotent_when_nothing_changed(tmp_path: Path):
    pipeline = _make_pipeline(FIXTURES, tmp_path)
    pipeline.reconcile_full_vault()
    second = pipeline.reconcile_full_vault()

    assert second.indexed == []
    assert len(second.unchanged) > 0


def test_shrinking_file_end_to_end(tmp_path: Path):
    vault = tmp_path / "vault"
    vault.mkdir()
    note = vault / "shrinking.md"
    note.write_text("\n\n".join(f"## Section {i}\n\nContent {i}." for i in range(5)))

    pipeline = _make_pipeline(vault, tmp_path)
    pipeline.reconcile_full_vault()

    results_before = pipeline.vector_store.search([0.0] * 8, limit=100, include_conflicts=True)
    assert len({r.chunk_index for r in results_before if r.path == "shrinking.md"}) == 5

    note.write_text("\n\n".join(f"## Section {i}\n\nNew {i}." for i in range(3)))
    pipeline.reconcile_full_vault()

    results_after = pipeline.vector_store.search([0.0] * 8, limit=100, include_conflicts=True)
    remaining = sorted(r.chunk_index for r in results_after if r.path == "shrinking.md")
    assert remaining == [0, 1, 2]


def test_memory_subtree_notes_are_tagged_on_index(tmp_path: Path):
    vault = tmp_path / "vault"
    vault.mkdir(parents=True)
    memory_dir = vault / "_memory" / "goals"
    memory_dir.mkdir(parents=True)
    (memory_dir / "learn-rust.md").write_text("# Learn Rust\n\nWork through the book.")
    (vault / "ordinary.md").write_text("# Ordinary\n\nJust a regular note.")

    pipeline = _make_pipeline(vault, tmp_path)
    pipeline.reconcile_full_vault()

    results = pipeline.vector_store.search([0.0] * 8, limit=100, include_conflicts=True)
    memory_result = next(r for r in results if r.path == "_memory/goals/learn-rust.md")
    ordinary_result = next(r for r in results if r.path == "ordinary.md")

    assert memory_result.is_memory is True
    assert memory_result.memory_type == "goals"
    assert ordinary_result.is_memory is False
    assert ordinary_result.memory_type is None


def test_digital_pdf_is_indexed_and_searchable(tmp_path: Path):
    vault = tmp_path / "vault"
    vault.mkdir()
    make_digital_pdf(vault / "report.pdf", ["Quarterly numbers look good this year."])

    pipeline = _make_pipeline(vault, tmp_path)
    report = pipeline.reconcile_full_vault()

    assert "report.pdf" in report.indexed
    assert not report.errors

    results = pipeline.vector_store.search([0.0] * 8, limit=100, include_conflicts=True)
    pdf_result = next(r for r in results if r.path == "report.pdf")
    assert pdf_result.source_type == "pdf"
    assert "Quarterly numbers" in pdf_result.text


def test_scanned_pdf_is_skipped_not_errored(tmp_path: Path):
    vault = tmp_path / "vault"
    vault.mkdir()
    make_scanned_pdf(vault / "scanned.pdf", num_pages=2)

    pipeline = _make_pipeline(vault, tmp_path)
    report = pipeline.reconcile_full_vault()

    assert "scanned.pdf" in report.skipped
    assert not report.errors
    assert "scanned.pdf" not in report.indexed

    results = pipeline.vector_store.search([0.0] * 8, limit=100, include_conflicts=True)
    assert not any(r.path == "scanned.pdf" for r in results)

    # a second reconcile shouldn't keep retrying the same unreadable file
    second = pipeline.reconcile_full_vault()
    assert "scanned.pdf" in second.unchanged
    assert "scanned.pdf" not in second.skipped


def test_move_to_trash_clears_index_for_whole_folder(tmp_path: Path):
    vault = tmp_path / "vault"
    vault.mkdir()
    vault_service = VaultService(vault)
    vault_service.create_note("Test/a.md", body="# A\n\nContent A.")
    vault_service.create_note("Test/b.md", body="# B\n\nContent B.")
    vault_service.create_note("keep.md", body="# Keep\n\nUnrelated note.")

    pipeline = _make_pipeline(vault, tmp_path)
    pipeline.reconcile_full_vault()
    results_before = pipeline.vector_store.search([0.0] * 8, limit=100, include_conflicts=True)
    assert {r.path for r in results_before} >= {"Test/a.md", "Test/b.md", "keep.md"}

    # This is exactly what tools/trash.py's move_to_trash tool does: find affected
    # indexed paths first, move the folder, then clear each affected path from the index.
    affected = vault_service.paths_under("Test")
    vault_service.move_to_trash("Test")
    for path in affected:
        pipeline.delete_path(path)

    results_after = pipeline.vector_store.search([0.0] * 8, limit=100, include_conflicts=True)
    remaining_paths = {r.path for r in results_after}
    assert remaining_paths == {"keep.md"}
    assert (vault / ".trash" / "Test" / "a.md").exists()
    assert (vault / ".trash" / "Test" / "b.md").exists()


def test_deleting_file_from_disk_removes_it_from_index(tmp_path: Path):
    vault = tmp_path / "vault"
    vault.mkdir()
    (vault / "temp.md").write_text("# Temp\n\nWill be deleted.")

    pipeline = _make_pipeline(vault, tmp_path)
    pipeline.reconcile_full_vault()
    assert any(
        r.path == "temp.md"
        for r in pipeline.vector_store.search([0.0] * 8, limit=100, include_conflicts=True)
    )

    (vault / "temp.md").unlink()
    report = pipeline.reconcile_full_vault()

    assert report.deleted == ["temp.md"]
    assert not any(
        r.path == "temp.md"
        for r in pipeline.vector_store.search([0.0] * 8, limit=100, include_conflicts=True)
    )
