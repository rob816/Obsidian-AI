from obsidian_ai.vault_map import render_vault_map


def test_empty_vault_renders_nothing():
    assert render_vault_map([], max_paths=100) == ""


def test_every_path_is_listed_under_the_cap():
    paths = ["Projects/Project A.md", "Home.md", "scan.pdf"]
    rendered = render_vault_map(paths, max_paths=100)
    for path in paths:
        assert path in rendered
    assert "3 indexable files" in rendered


def test_paths_are_sorted_regardless_of_input_order():
    rendered = render_vault_map(["z.md", "a.md", "m.md"], max_paths=100)
    body = [line for line in rendered.splitlines() if line.endswith(".md")]
    assert body == ["a.md", "m.md", "z.md"]


def test_under_cap_tells_the_model_to_read_directly():
    rendered = render_vault_map(["Home.md"], max_paths=100)
    assert "read_note" in rendered
    assert "too large" not in rendered


def test_over_cap_collapses_to_folder_counts():
    paths = [f"Daily Notes/2026-08-{day:02d}.md" for day in range(1, 11)] + ["Home.md"]
    rendered = render_vault_map(paths, max_paths=5)

    assert "Daily Notes/ (10 files)" in rendered
    assert "(1 file at the vault root)" in rendered
    # The whole point of the fallback: individual paths must NOT be listed.
    assert "2026-08-01" not in rendered
    assert "Home.md" not in rendered


def test_over_cap_points_at_the_tools_that_still_work():
    paths = [f"n{i}.md" for i in range(10)]
    rendered = render_vault_map(paths, max_paths=5)
    assert "list_notes" in rendered
    assert "search_notes" in rendered


def test_cap_boundary_is_inclusive():
    paths = ["a.md", "b.md", "c.md"]
    assert "a.md" in render_vault_map(paths, max_paths=3)
    assert "a.md" not in render_vault_map(paths, max_paths=2)


def test_file_count_is_singular_for_one_file():
    rendered = render_vault_map(["Folder/only.md", "a.md", "b.md"], max_paths=2)
    assert "Folder/ (1 file)" in rendered
