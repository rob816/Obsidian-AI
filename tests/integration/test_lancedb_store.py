"""Real local LanceDB exercised through the actual ChunkRecord schema, incl. list/nullable
columns, since that's where LanceDB merge_insert schema-mismatch bugs concentrate.
"""

from pathlib import Path

from obsidian_ai.models.chunk import VectorRecord
from obsidian_ai.vectorstore.lancedb_store import LanceDBVectorStore


def _record(path: str, idx: int, text: str, **overrides) -> VectorRecord:
    defaults = dict(
        id=f"{path}#{idx:04d}",
        path=path,
        chunk_index=idx,
        text=text,
        heading_trail=["Some", "Heading"],
        links=["Linked Note"],
        vector=[0.1, 0.2, 0.3, 0.4],
    )
    defaults.update(overrides)
    return VectorRecord(**defaults)


def test_upsert_and_search_roundtrip(tmp_path: Path):
    store = LanceDBVectorStore(tmp_path / "db", dimension=4)
    store.upsert_chunks([_record("a.md", 0, "hello world")])

    results = store.search([0.1, 0.2, 0.3, 0.4], limit=5)
    assert len(results) == 1
    assert results[0].path == "a.md"
    assert results[0].heading_trail == ["Some", "Heading"]
    assert results[0].links == ["Linked Note"]


def test_conflict_copies_excluded_by_default(tmp_path: Path):
    store = LanceDBVectorStore(tmp_path / "db", dimension=4)
    store.upsert_chunks(
        [
            _record("a.md", 0, "normal note"),
            _record("a (conflicted copy).md", 0, "conflicted note", is_conflict_copy=True),
        ]
    )

    default_results = store.search([0.1, 0.2, 0.3, 0.4], limit=10)
    assert {r.path for r in default_results} == {"a.md"}

    with_conflicts = store.search([0.1, 0.2, 0.3, 0.4], limit=10, include_conflicts=True)
    assert {r.path for r in with_conflicts} == {"a.md", "a (conflicted copy).md"}


def test_shrinking_chunk_count_removes_stale_rows(tmp_path: Path):
    store = LanceDBVectorStore(tmp_path / "db", dimension=4)
    store.upsert_chunks([_record("a.md", i, f"chunk {i}") for i in range(5)])
    store.upsert_chunks([_record("a.md", i, f"new chunk {i}") for i in range(3)])
    store.delete_stale("a.md", keep_below=3)

    results = store.search([0.1, 0.2, 0.3, 0.4], limit=10)
    assert sorted(r.chunk_index for r in results) == [0, 1, 2]
    assert all(r.text.startswith("new chunk") for r in results)


def test_apostrophe_in_path_is_escaped_on_delete(tmp_path: Path):
    store = LanceDBVectorStore(tmp_path / "db", dimension=4)
    path = "Robin's Notes.md"
    store.upsert_chunks([_record(path, 0, "hello")])
    assert len(store.search([0.1, 0.2, 0.3, 0.4], limit=10)) == 1

    store.delete_path(path)
    assert store.search([0.1, 0.2, 0.3, 0.4], limit=10) == []


def test_count_chunks_and_count_notes(tmp_path: Path):
    store = LanceDBVectorStore(tmp_path / "db", dimension=4)
    assert store.count_chunks() == 0
    assert store.count_notes() == 0

    store.upsert_chunks(
        [
            _record("a.md", 0, "chunk 0"),
            _record("a.md", 1, "chunk 1"),
            _record("b.md", 0, "chunk 0"),
        ]
    )

    assert store.count_chunks() == 3
    assert store.count_notes() == 2


def test_reopening_existing_table_preserves_data(tmp_path: Path):
    db_path = tmp_path / "db"
    store1 = LanceDBVectorStore(db_path, dimension=4)
    store1.upsert_chunks([_record("a.md", 0, "persisted")])

    store2 = LanceDBVectorStore(db_path, dimension=4)
    results = store2.search([0.1, 0.2, 0.3, 0.4], limit=10)
    assert len(results) == 1
    assert results[0].text == "persisted"
