import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from opossum import cli, github

LIST = """\
# Awesome Possums [![Awesome](https://awesome.re/badge.svg)](https://awesome.re)

> A curated list of awesome possum resources.

## Contents

- [Tools](#tools)

## Tools

- [Alpha](https://alpha.example) - The first tool.

## Contributing

Send a pull request.
"""


class CliTestCase(unittest.TestCase):
    """Runs the CLI inside a throwaway directory."""

    def setUp(self):
        self._cwd = Path.cwd()
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        os.chdir(self.root)
        self.addCleanup(self._cleanup)

    def _cleanup(self):
        os.chdir(self._cwd)
        self._tmp.cleanup()

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def write_list(self, text=LIST):
        (self.root / "README.md").write_text(text, encoding="utf-8")

    def readme(self):
        return (self.root / "README.md").read_text(encoding="utf-8")


class InitTest(CliTestCase):
    def test_creates_a_lintable_list(self):
        code, out, _ = self.run_cli("init", "Possums")
        self.assertEqual(code, 0)
        self.assertIn("Awesome Possums", out)
        for name in ("README.md", "contributing.md", "code-of-conduct.md", "license"):
            self.assertTrue((self.root / name).is_file(), name)
        self.assertTrue((self.root / ".github/workflows/lint.yml").is_file())
        self.assertEqual(self.run_cli("lint")[0], 0)

    def test_refuses_to_overwrite(self):
        self.run_cli("init", "Possums")
        code, _, err = self.run_cli("init", "Possums")
        self.assertEqual(code, 2)
        self.assertIn("refusing to overwrite", err)
        self.assertEqual(self.run_cli("init", "Possums", "--force")[0], 0)

    def test_options(self):
        self.run_cli(
            "init",
            "Possums",
            "--license",
            "mit",
            "--author",
            "Yam",
            "--no-workflow",
            "--section",
            "Books",
            "--description",
            "Everything about possums.",
        )
        self.assertIn("MIT License", (self.root / "license").read_text())
        self.assertIn("Yam", (self.root / "license").read_text())
        self.assertFalse((self.root / ".github").exists())
        self.assertIn("## Books", self.readme())
        self.assertIn("> Everything about possums.", self.readme())


class AddRemoveTest(CliTestCase):
    def setUp(self):
        super().setUp()
        self.write_list()

    def test_add(self):
        code, out, _ = self.run_cli(
            "add", "Bravo", "https://bravo.example", "-s", "Tools", "-d", "Second."
        )
        self.assertEqual(code, 0)
        self.assertIn("Added Bravo to Tools", out)
        self.assertIn("- [Bravo](https://bravo.example) - Second.", self.readme())

    def test_add_defaults_to_the_only_section(self):
        self.assertEqual(self.run_cli("add", "Bravo", "https://bravo.example")[0], 0)
        self.assertIn("bravo.example", self.readme())

    def test_add_requires_a_section_when_ambiguous(self):
        self.run_cli("section", "add", "Books")
        code, _, err = self.run_cli("add", "Bravo", "https://bravo.example")
        self.assertEqual(code, 2)
        self.assertIn("--section", err)

    def test_add_creates_a_section_and_updates_the_toc(self):
        code, _, _ = self.run_cli(
            "add", "Bravo", "https://bravo.example", "-s", "Books", "--create-section", "-d", "B."
        )
        self.assertEqual(code, 0)
        self.assertIn("- [Books](#books)", self.readme())
        self.assertIn("## Books", self.readme())

    def test_add_rejects_duplicates(self):
        code, _, err = self.run_cli("add", "Copy", "https://alpha.example")
        self.assertEqual(code, 2)
        self.assertIn("already listed", err)

    def test_dry_run_leaves_the_file_alone(self):
        before = self.readme()
        code, out, _ = self.run_cli(
            "add", "Bravo", "https://bravo.example", "-n", "-d", "Second."
        )
        self.assertEqual(code, 0)
        self.assertIn("+- [Bravo](https://bravo.example) - Second.", out)
        self.assertEqual(self.readme(), before)

    def test_add_a_bare_github_url(self):
        repo = github.Repo(owner="yamz8", name="opossum", description="a cli for awesome lists")
        with mock.patch.object(github, "fetch_repo", return_value=repo):
            code, _, _ = self.run_cli("add", "https://github.com/yamz8/opossum", "--fetch")
        self.assertEqual(code, 0)
        self.assertIn(
            "- [opossum](https://github.com/yamz8/opossum) - A cli for awesome lists.",
            self.readme(),
        )

    def test_remove(self):
        code, out, _ = self.run_cli("rm", "https://alpha.example")
        self.assertEqual(code, 0)
        self.assertIn("Removed Alpha", out)
        self.assertNotIn("alpha.example", self.readme())

    def test_remove_unknown(self):
        code, _, err = self.run_cli("rm", "https://nope.example")
        self.assertEqual(code, 2)
        self.assertIn("no entry matching", err)


class SectionCommandTest(CliTestCase):
    def setUp(self):
        super().setUp()
        self.write_list()

    def test_add_and_list(self):
        self.run_cli("section", "add", "Books", "--after", "Tools")
        code, out, _ = self.run_cli("section", "list")
        self.assertEqual(code, 0)
        self.assertEqual(out.split("\n")[:3], ["Tools (1)", "Books", "Contributing"])

    def test_list_json(self):
        _, out, _ = self.run_cli("section", "list", "--json")
        data = json.loads(out)
        tools = [row for row in data if row["title"] == "Tools"][0]
        self.assertEqual(tools, {"title": "Tools", "level": 2, "anchor": "tools", "entries": 1})

    def test_rename_updates_the_toc(self):
        self.assertEqual(self.run_cli("section", "rename", "Tools", "Utilities")[0], 0)
        self.assertIn("## Utilities", self.readme())
        self.assertIn("- [Utilities](#utilities)", self.readme())

    def test_remove_needs_force(self):
        code, _, err = self.run_cli("section", "rm", "Tools")
        self.assertEqual(code, 2)
        self.assertIn("--force", err)
        self.assertEqual(self.run_cli("section", "rm", "Tools", "--force")[0], 0)
        self.assertNotIn("## Tools", self.readme())


class TocFmtLintTest(CliTestCase):
    def test_toc_check_and_rebuild(self):
        self.write_list(LIST.replace("- [Tools](#tools)", "- [Stale](#stale)"))
        self.assertEqual(self.run_cli("toc", "--check")[0], 1)
        self.assertEqual(self.run_cli("toc")[0], 0)
        self.assertIn("- [Tools](#tools)", self.readme())
        self.assertEqual(self.run_cli("toc", "--check")[0], 0)

    def test_toc_without_a_contents_section(self):
        self.write_list("# Awesome\n\n> Hi.\n\n## Tools\n\n- [A](https://a.example) - A.\n")
        code, _, err = self.run_cli("toc")
        self.assertEqual(code, 2)
        self.assertIn("no '## Contents' section", err)

    def test_fmt_check_and_fix(self):
        self.write_list(LIST.replace("- [Alpha]", "*  [Alpha]"))
        self.assertEqual(self.run_cli("fmt", "--check")[0], 1)
        self.assertEqual(self.run_cli("fmt")[0], 0)
        self.assertIn("- [Alpha](https://alpha.example)", self.readme())
        self.assertEqual(self.run_cli("fmt", "--check")[0], 0)

    def test_fmt_sort(self):
        self.write_list(
            LIST.replace(
                "- [Alpha](https://alpha.example) - The first tool.",
                "- [Zulu](https://zulu.example) - Last.\n- [Alpha](https://alpha.example) - The first tool.",
            )
        )
        self.run_cli("fmt", "--sort")
        body = self.readme()
        self.assertLess(body.index("Alpha]"), body.index("Zulu]"))

    def test_lint_exit_codes(self):
        self.write_list()
        (self.root / "license").write_text("CC0")
        (self.root / "contributing.md").write_text("Contribute")
        self.assertEqual(self.run_cli("lint")[0], 0)
        self.write_list(LIST.replace("- The first tool.", "- lowercase"))
        self.assertEqual(self.run_cli("lint")[0], 0)
        self.assertEqual(self.run_cli("lint", "--strict")[0], 1)
        self.write_list(LIST.replace("> A curated list of awesome possum resources.\n", ""))
        self.assertEqual(self.run_cli("lint")[0], 1)

    def test_lint_json(self):
        self.write_list(LIST.replace("> A curated list of awesome possum resources.\n", ""))
        code, out, _ = self.run_cli("lint", "--json")
        self.assertEqual(code, 1)
        payload = json.loads(out)
        self.assertIn("description", {issue["rule"] for issue in payload})


class ReadOnlyCommandTest(CliTestCase):
    def setUp(self):
        super().setUp()
        self.write_list()

    def test_ls(self):
        code, out, _ = self.run_cli("ls")
        self.assertEqual(code, 0)
        self.assertIn("Tools:", out)
        self.assertIn("Alpha - https://alpha.example", out)

    def test_ls_urls_and_json(self):
        self.assertEqual(self.run_cli("ls", "--urls")[1].strip(), "https://alpha.example")
        payload = json.loads(self.run_cli("ls", "--json")[1])
        self.assertEqual(payload[0]["name"], "Alpha")
        self.assertEqual(payload[0]["section"], "Tools")

    def test_ls_filtered_by_section(self):
        self.assertIn("no entries", self.run_cli("ls", "-s", "Books")[1])

    def test_stats(self):
        payload = json.loads(self.run_cli("stats", "--json")[1])
        self.assertEqual(payload["entries"], 1)
        self.assertEqual(payload["described"], 1)
        self.assertEqual(payload["domains"], {"alpha.example": 1})
        self.assertIn("Tools", payload["per_section"])

    def test_check_reports_broken_links(self):
        with mock.patch("opossum.links.check_url", return_value=(404, "")):
            code, out, _ = self.run_cli("check")
        self.assertEqual(code, 1)
        self.assertIn("404", out)
        with mock.patch("opossum.links.check_url", return_value=(200, "")):
            code, out, _ = self.run_cli("check")
        self.assertEqual(code, 0)
        self.assertIn("1/1 links ok", out)

    def test_enrich_fills_missing_descriptions(self):
        self.write_list(LIST.replace(" - The first tool.", ""))
        repo = github.Repo(owner="a", name="alpha", description="the first tool")
        with mock.patch.object(github, "parse_repo_url", return_value=("a", "alpha")), mock.patch.object(
            github, "fetch_repo", return_value=repo
        ):
            code, out, _ = self.run_cli("enrich")
        self.assertEqual(code, 0)
        self.assertIn("Filled in 1 description", out)
        self.assertIn("- [Alpha](https://alpha.example) - The first tool.", self.readme())


class PathResolutionTest(CliTestCase):
    def test_finds_the_readme_in_a_parent_directory(self):
        self.write_list()
        nested = self.root / "docs" / "deep"
        nested.mkdir(parents=True)
        os.chdir(nested)
        self.assertEqual(self.run_cli("ls")[0], 0)

    def test_explicit_path_to_a_directory(self):
        self.write_list()
        sub = self.root / "sub"
        sub.mkdir()
        os.chdir(sub)
        self.assertEqual(self.run_cli("ls", "-p", str(self.root))[0], 0)

    def test_missing_file(self):
        code, _, err = self.run_cli("ls", "-p", "nope.md")
        self.assertEqual(code, 2)
        self.assertIn("does not exist", err)


if __name__ == "__main__":
    unittest.main()
