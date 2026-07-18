from obsidian_ai.indexing.filename_compat import check_filename_compat


def test_clean_paths_produce_no_issues():
    paths = [
        "Note.md",
        "Projects/Project A.md",
        "Sub folder/nested/O'Brien's note.md",  # apostrophes are fine everywhere
        "scan.pdf",
    ]
    assert check_filename_compat(paths) == []


def test_double_quote_is_flagged():
    issues = check_filename_compat(['GBC "The Printening".md'])
    assert len(issues) == 1
    assert issues[0].path == 'GBC "The Printening".md'
    assert '"' in issues[0].problem


def test_each_forbidden_character_is_flagged():
    for ch in '"*:<>?|\\':
        issues = check_filename_compat([f"note{ch}name.md"])
        assert len(issues) == 1, f"expected {ch!r} to be flagged"


def test_forbidden_char_in_directory_component_is_flagged():
    issues = check_filename_compat(["Q: Finance/report.md"])
    assert len(issues) == 1
    assert ":" in issues[0].problem


def test_component_ending_in_space_or_dot_is_flagged():
    for path in ["folder /note.md", "folder./note.md"]:
        issues = check_filename_compat([path])
        assert len(issues) == 1, f"expected {path!r} to be flagged"
        assert "space or dot" in issues[0].problem


def test_stem_trailing_space_flagged_as_possible_stripped_character():
    # what Drive's character-stripping leaves behind on Windows:
    # 'GBC "The Printening".md' in the cloud -> "GBC  The Printening .md" locally
    issues = check_filename_compat(["GBC  The Printening .md"])
    assert len(issues) == 1
    assert "artifact" in issues[0].problem


def test_multiple_paths_report_only_offenders():
    issues = check_filename_compat(["ok.md", "bad|pipe.md", "also ok.pdf"])
    assert [i.path for i in issues] == ["bad|pipe.md"]
