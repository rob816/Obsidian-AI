from obsidian_ai.frontmatter_utils import dumps, load_text, update_keys


def test_partial_update_preserves_untouched_keys():
    post = load_text(
        """---
title: Original Title
tags: [a, b]
status: draft
---
Body content.
"""
    )
    update_keys(post, {"status": "done"})

    assert post["title"] == "Original Title"
    assert post["tags"] == ["a", "b"]
    assert post["status"] == "done"


def test_dumps_preserves_key_order():
    post = load_text(
        """---
zebra: 1
alpha: 2
middle: 3
---
Body.
"""
    )
    update_keys(post, {"middle": 4})
    output = dumps(post)

    assert output.index("zebra") < output.index("alpha") < output.index("middle")


def test_frontmatter_comments_are_not_preserved_known_limitation():
    """Documents a real, accepted v1 limitation (see plan Risks).

    If a future python-frontmatter/PyYAML upgrade ever starts preserving comments,
    this test will fail loudly - that's the point: it's a signal to update the docs
    and the plan's Risks section, not a bug to silently fix here.
    """
    post = load_text(
        """---
title: Has A Comment
# this comment should NOT survive round-tripping
tags: [a]
---
Body.
"""
    )
    output = dumps(post)
    assert "this comment should NOT survive" not in output
