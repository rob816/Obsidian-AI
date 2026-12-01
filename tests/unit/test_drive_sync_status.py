import sqlite3
from pathlib import Path

import pytest

from obsidian_ai.indexing import drive_sync_status
from obsidian_ai.indexing.drive_sync_status import check_drive_sync_status


def _make_mirror_db(path: Path, root_parent: int) -> Path:
    """A minimal mirror_sqlite.db: My Drive/Obsidian Vaults/Work with one synced and
    one pending note. `root_parent` is the negative id Drive uses for the root's parent."""
    con = sqlite3.connect(path)
    con.execute(
        "CREATE TABLE mirror_item (local_stable_id INTEGER, parent_local_stable_id INTEGER, "
        "local_filename TEXT, local_md5_checksum TEXT, cloud_md5_checksum TEXT)"
    )
    con.executemany(
        "INSERT INTO mirror_item VALUES (?, ?, ?, ?, ?)",
        [
            (1, root_parent, "My Drive", None, None),
            (2, 1, "Obsidian Vaults", None, None),
            (3, 2, "Work", None, None),
            (10, 3, "Synced.md", "aaa", "aaa"),
            (11, 3, "Pending.md", "bbb", "ccc"),
        ],
    )
    con.commit()
    con.close()
    return path


@pytest.fixture
def vault_path(tmp_path: Path) -> Path:
    vault = tmp_path / "My Drive" / "Obsidian Vaults" / "Work"
    vault.mkdir(parents=True)
    return vault


# -1 is what the code originally assumed; -4 is what a real Mac install uses
# (root_config id 4), which made every path walk fail before this was fixed.
@pytest.mark.parametrize("root_parent", [-1, -4])
def test_counts_synced_pending_and_unknown_for_any_negative_root(
    tmp_path: Path, vault_path: Path, monkeypatch: pytest.MonkeyPatch, root_parent: int
) -> None:
    db = _make_mirror_db(tmp_path / "mirror_sqlite.db", root_parent)
    monkeypatch.setattr(drive_sync_status, "_candidate_dbs", lambda: [db])

    status = check_drive_sync_status(vault_path, ["Synced.md", "Pending.md", "Missing.md"])

    assert status.available is True
    assert status.error is None
    assert (status.synced_count, status.pending_count, status.unknown_count) == (1, 1, 1)


def test_parent_chain_that_never_reaches_a_root_matches_nothing(
    tmp_path: Path, vault_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # parent 99 doesn't exist and isn't negative: the walk must give up, not guess
    db = _make_mirror_db(tmp_path / "mirror_sqlite.db", root_parent=99)
    monkeypatch.setattr(drive_sync_status, "_candidate_dbs", lambda: [db])

    status = check_drive_sync_status(vault_path, ["Synced.md", "Pending.md"])

    assert status.available is False
    assert status.error == "vault not found under a detected Google Drive account"
