import tempfile
import unittest
from pathlib import Path

from opossum.lint import ERROR, WARNING, has_errors, lint
from opossum.parser import parse

GOOD = """\
# Awesome Possums [![Awesome](https://awesome.re/badge.svg)](https://awesome.re)

> A curated list of awesome possum resources.

## Contents

- [Tools](#tools)

## Tools

- [Alpha](https://alpha.example) - The first tool.
- [Bravo](https://bravo.example) - The second tool.

## Contributing

Send a pull request.
"""


def rules(issues, severity=None):
    return {i.rule for i in issues if severity is None or i.severity == severity}


class LintTest(unittest.TestCase):
    def lint(self, text, **kwargs):
        return lint(parse(text), text=text, **kwargs)

    def test_a_good_list_is_clean(self):
        self.assertEqual(self.lint(GOOD), [])

    def test_missing_title(self):
        issues = self.lint("## Tools\n\n- [A](https://a.example) - A.\n")
        self.assertIn("title", rules(issues, ERROR))

    def test_missing_description_and_badge(self):
        issues = self.lint("# Awesome Possums\n\n## Tools\n\n- [A](https://a.example) - A.\n")
        self.assertIn("description", rules(issues, ERROR))
        self.assertIn("awesome-badge", rules(issues, WARNING))

    def test_description_style(self):
        issues = self.lint(GOOD.replace("> A curated list of awesome possum resources.", "> lists"))
        self.assertEqual(
            [i.severity for i in issues if i.rule == "description"], [WARNING, WARNING]
        )

    def test_stale_toc(self):
        issues = self.lint(GOOD.replace("- [Tools](#tools)", "- [Nope](#nope)"))
        self.assertIn("toc", rules(issues, WARNING))
        self.assertIn("dead-anchor", rules(issues, ERROR))

    def test_a_curated_toc_is_allowed(self):
        """Listing extra sections, such as the footer ones, is fine."""
        text = GOOD.replace(
            "- [Tools](#tools)", "- [Awesome Possums](#awesome-possums)\n- [Tools](#tools)"
        )
        self.assertEqual(rules(self.lint(text)), set())

    def test_toc_out_of_order(self):
        text = GOOD.replace("## Contributing", "## Books\n\n- [B](https://b.example) - B.\n\n## Contributing")
        text = text.replace("- [Tools](#tools)", "- [Books](#books)\n- [Tools](#tools)")
        issues = [i for i in self.lint(text) if i.rule == "toc"]
        self.assertEqual(len(issues), 1)
        self.assertIn("document order", issues[0].message)

    def test_missing_toc(self):
        text = GOOD.replace("## Contents\n\n- [Tools](#tools)\n\n", "")
        issues = self.lint(text.replace("## Contributing", "## Books\n\n- [B](https://b.example) - B.\n\n## Contributing"))
        self.assertIn("toc", rules(issues, ERROR))

    def test_duplicate_heading_and_link(self):
        text = GOOD.replace(
            "- [Bravo](https://bravo.example) - The second tool.",
            "- [Bravo](https://alpha.example) - The second tool.",
        )
        issues = self.lint(text)
        self.assertIn("entry-duplicate", rules(issues, ERROR))

    def test_entry_description_style(self):
        text = GOOD.replace("- [Alpha](https://alpha.example) - The first tool.", "- [Alpha](https://alpha.example) - the first tool")
        issues = self.lint(text)
        self.assertEqual(len([i for i in issues if i.rule == "entry-description"]), 2)

    def test_entry_without_description(self):
        text = GOOD.replace(" - The first tool.", "")
        self.assertIn("entry-description", rules(self.lint(text), WARNING))

    def test_unsorted_entries(self):
        text = GOOD.replace("Alpha", "Zulu")
        self.assertIn("entry-sorted", rules(self.lint(text), WARNING))

    def test_http_and_tracking_urls(self):
        text = GOOD.replace("https://alpha.example", "http://alpha.example?utm_source=x")
        self.assertEqual(len([i for i in self.lint(text) if i.rule == "entry-url"]), 2)

    def test_trailing_whitespace(self):
        text = GOOD.replace("## Tools\n", "## Tools  \n")
        self.assertIn("whitespace", rules(self.lint(text), WARNING))

    def test_missing_newline_at_end_of_file(self):
        self.assertIn("whitespace", rules(self.lint(GOOD.rstrip("\n")), WARNING))

    def test_repository_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            issues = self.lint(GOOD, root=root)
            self.assertEqual(rules(issues), {"license", "contributing"})
            (root / "license").write_text("CC0")
            (root / "contributing.md").write_text("Contribute")
            self.assertEqual(self.lint(GOOD, root=root), [])

    def test_has_errors(self):
        self.assertFalse(has_errors(self.lint(GOOD)))
        self.assertTrue(has_errors(self.lint("## Only\n")))

    def test_issues_are_sorted_by_line(self):
        text = GOOD.replace("https://alpha.example", "http://alpha.example")
        issues = self.lint(text)
        self.assertEqual([i.line for i in issues], sorted(i.line for i in issues))


if __name__ == "__main__":
    unittest.main()
