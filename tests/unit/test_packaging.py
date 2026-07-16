"""Sanity check that the package installs and imports cleanly."""

import obsidian_ai


def test_package_imports():
    assert obsidian_ai is not None
