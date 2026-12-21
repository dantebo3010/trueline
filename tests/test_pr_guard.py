"""The pull request guard: the rules CONTRIBUTING.md states, checked as strings.

The guard runs on someone else's pull request, so these tests are about the decisions it
makes rather than about a page. Each case is a pull request shape that has happened here or
would be easy to get wrong: a behaviour change with no test, a test with no changelog line, a
new dependency, a number with no command behind it, and the two shapes that must stay quiet
(docs only, and a change that brings all its evidence with it).
"""
from __future__ import annotations

import unittest

from tools.pr_guard import findings, has_command, dependencies, render

BASE = """[project]
name = "trueline-gate"
dependencies = []
"""

WITH_DEPENDENCY = """[project]
name = "trueline-gate"
dependencies = ["fastembed>=0.4"]
"""


class GuardTest(unittest.TestCase):
    def test_a_behaviour_change_with_no_test_is_named(self) -> None:
        items = findings(["trueline_gate/bm25.py"], "", BASE, BASE)
        titles = [t for t, _ in items]
        self.assertIn("A test for the behaviour change", titles)
        self.assertIn("`trueline_gate/bm25.py`", items[0][1])

    def test_a_behaviour_change_with_a_test_still_needs_the_changelog_line(self) -> None:
        items = findings(["trueline_gate/bm25.py", "tests/test_bm25.py"], "", BASE, BASE)
        titles = [t for t, _ in items]
        self.assertNotIn("A test for the behaviour change", titles)
        self.assertIn("A CHANGELOG line", titles)

    def test_a_change_with_a_test_and_a_changelog_line_is_quiet(self) -> None:
        files = ["trueline_gate/bm25.py", "tests/test_bm25.py", "CHANGELOG.md"]
        self.assertEqual(findings(files, "", BASE, BASE), [])

    def test_a_new_dependency_on_the_fast_path_is_named(self) -> None:
        items = findings(["pyproject.toml"], "", BASE, WITH_DEPENDENCY)
        titles = [t for t, _ in items]
        self.assertIn("A dependency on the fast path", titles)
        self.assertIn("fastembed>=0.4", items[0][1])

    def test_an_extra_is_not_a_fast_path_dependency(self) -> None:
        head = BASE + '\n[project.optional-dependencies]\ndense = ["fastembed>=0.4"]\n'
        self.assertEqual(dependencies(head), [])
        self.assertEqual(findings(["pyproject.toml"], "", BASE, head), [])

    def test_a_number_with_no_command_is_named(self) -> None:
        items = findings(["README.md"], "Corrects a figure.", BASE, BASE)
        self.assertEqual([t for t, _ in items], ["The command behind the number"])

    def test_a_number_with_a_command_in_the_body_is_quiet(self) -> None:
        body = "`python -m tools.show_gap` now prints 2.1%, so the page says 2.1%."
        self.assertTrue(has_command(body))
        self.assertEqual(findings(["README.md"], body, BASE, BASE), [])

    def test_a_fenced_block_counts_as_a_command(self) -> None:
        body = "What I ran:\n\n```console\n$ trueline gate --folder notes\n```\n"
        self.assertTrue(has_command(body))

    def test_a_docs_only_change_is_quiet(self) -> None:
        self.assertEqual(findings(["docs/mcp.md", "CONTRIBUTING.md"], "", BASE, BASE), [])

    def test_the_comment_names_every_missing_thing_and_says_it_updates(self) -> None:
        items = findings(["trueline_gate/bm25.py", "pyproject.toml"], "", BASE, WITH_DEPENDENCY)
        text = render(items)
        self.assertIn("<!-- trueline-guard -->", text)
        self.assertIn("A test for the behaviour change", text)
        self.assertIn("A CHANGELOG line", text)
        self.assertIn("A dependency on the fast path", text)
        self.assertIn("updates itself", text)


if __name__ == "__main__":
    unittest.main()
