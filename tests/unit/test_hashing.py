from pathlib import Path

from obsidian_ai.indexing.hashing import sha256_bytes, sha256_file


def test_identical_content_same_hash_regardless_of_path(tmp_path: Path):
    a = tmp_path / "a.md"
    b = tmp_path / "b.md"
    a.write_text("same content")
    b.write_text("same content")
    assert sha256_file(a) == sha256_file(b)


def test_whitespace_change_produces_different_hash(tmp_path: Path):
    a = tmp_path / "a.md"
    a.write_text("hello world")
    hash_before = sha256_file(a)
    a.write_text("hello world ")
    hash_after = sha256_file(a)
    assert hash_before != hash_after


def test_sha256_bytes_is_deterministic():
    assert sha256_bytes(b"abc") == sha256_bytes(b"abc")
    assert sha256_bytes(b"abc") != sha256_bytes(b"abd")
