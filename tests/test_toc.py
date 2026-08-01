import unittest

from opossum.parser import parse
from opossum.slug import Slugger, heading_text, slugify
from opossum.toc import build_toc, update_toc

WITH_TOC = """\
# Awesome Possums

> Possums.

## Contents

- [Wrong](#wrong)

## Tools

- [Alpha](https://alpha.example) - One.

### CLI Tools

- [Beta](https://beta.example) - Two.

## Contributing

Send a pull request.
"""


class SlugTest(unittest.TestCase):
    def test_slugify(self):
        self.assertEqual(slugify("CLI Tools"), "cli-tools")
        self.assertEqual(slugify("C++ & Friends"), "c--friends")
        self.assertEqual(slugify("Awesome [Possums](https://p.example)"), "awesome-possums")
        self.assertEqual(slugify("Data science"), "data-science")

    def test_heading_text_strips_badges(self):
        title = "Awesome Possums [![Awesome](https://awesome.re/badge.svg)](https://awesome.re)"
        self.assertEqual(heading_text(title), "Awesome Possums")

    def test_duplicate_slugs_get_suffixes(self):
        slugger = Slugger()
        self.assertEqual(slugger.slug("Tools"), "tools")
        self.assertEqual(slugger.slug("Tools"), "tools-1")
        self.assertEqual(slugger.slug("Tools"), "tools-2")


class BuildTocTest(unittest.TestCase):
    def test_nested_headings(self):
        doc = parse(WITH_TOC)
        rendered = build_toc(doc).render()
        self.assertEqual(
            rendered,
            ["- [Tools](#tools)", "  - [CLI Tools](#cli-tools)"],
        )

    def test_max_level(self):
        doc = parse(WITH_TOC)
        rendered = build_toc(doc, max_level=2).render()
        self.assertEqual(rendered, ["- [Tools](#tools)"])

    def test_footer_sections_follow_the_existing_convention(self):
        doc = parse(WITH_TOC.replace("- [Wrong](#wrong)", "- [Contributing](#contributing)"))
        names = [entry.name for entry in build_toc(doc).entries]
        self.assertIn("Contributing", names)

    def test_update_replaces_entries(self):
        doc = parse(WITH_TOC)
        self.assertTrue(update_toc(doc))
        self.assertIn("- [Tools](#tools)\n  - [CLI Tools](#cli-tools)", doc.render())
        self.assertNotIn("#wrong", doc.render())

    def test_update_is_idempotent(self):
        doc = parse(WITH_TOC)
        update_toc(doc)
        once = doc.render()
        self.assertFalse(update_toc(doc))
        self.assertEqual(doc.render(), once)

    def test_update_creates_the_list_when_missing(self):
        doc = parse(WITH_TOC.replace("- [Wrong](#wrong)\n", ""))
        self.assertTrue(update_toc(doc))
        self.assertIn("## Contents\n\n- [Tools](#tools)\n", doc.render())

    def test_no_toc_section(self):
        doc = parse("# Awesome\n\n## Tools\n\n- [A](https://a.example) - A.\n")
        self.assertFalse(update_toc(doc))


if __name__ == "__main__":
    unittest.main()
