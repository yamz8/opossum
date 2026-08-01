import unittest

from opossum.model import Text
from opossum.parser import parse, parse_entry

SAMPLE = """\
# Awesome Possums [![Awesome](https://awesome.re/badge.svg)](https://awesome.re)

> A curated list of awesome possum things.

## Contents

- [Tools](#tools)

## Tools

- [Alpha](https://alpha.example) - The first tool.
- [Beta](https://beta.example) - The second tool.
  - [Beta Plugin](https://beta.example/plugin) - A plugin.

## License

[CC0](license)
"""


class RoundTripTest(unittest.TestCase):
    def assert_round_trips(self, text):
        self.assertEqual(parse(text).render(), text)

    def test_sample(self):
        self.assert_round_trips(SAMPLE)

    def test_no_trailing_newline(self):
        self.assert_round_trips("# Awesome\n\n> Hi.")

    def test_empty(self):
        self.assert_round_trips("")

    def test_preamble_before_heading(self):
        self.assert_round_trips("<!-- comment -->\n\n# Awesome\n")

    def test_code_fence_is_not_parsed(self):
        text = "# Awesome\n\n## Tools\n\n```md\n- [Not](https://an.entry) - Nope.\n```\n"
        doc = parse(text)
        self.assertEqual(doc.render(), text)
        self.assertEqual(doc.find_section("Tools").entries(), [])

    def test_mixed_bullets_and_separators(self):
        self.assert_round_trips("# A\n\n## S\n\n* [X](https://x.example) — Dash.\n+ [Y](https://y.example)\n")

    def test_link_title_and_nested_parens(self):
        self.assert_round_trips(
            '# A\n\n## S\n\n- [X](https://x.example "Title") - One.\n'
            "- [Y](https://en.wikipedia.org/wiki/Opossum_(genus)) - Two.\n"
        )


class StructureTest(unittest.TestCase):
    def setUp(self):
        self.doc = parse(SAMPLE)

    def test_title_and_description(self):
        self.assertTrue(self.doc.title.startswith("Awesome Possums"))
        self.assertEqual(self.doc.description, "A curated list of awesome possum things.")

    def test_sections(self):
        titles = [section.title for section in self.doc.sections]
        self.assertEqual(titles[0].split(" [")[0], "Awesome Possums")
        self.assertIn("Tools", titles)
        self.assertIsNotNone(self.doc.toc_section())
        self.assertEqual(
            [s.title for s in self.doc.content_sections()], ["Tools", "License"]
        )

    def test_entries_and_depth(self):
        entries = self.doc.find_section("Tools").entries()
        self.assertEqual([e.name for e in entries], ["Alpha", "Beta", "Beta Plugin"])
        self.assertEqual([e.depth for e in entries], [0, 0, 1])
        self.assertEqual(entries[0].description, "The first tool.")
        self.assertEqual(entries[0].line, 11)

    def test_find_section_by_slug_and_case(self):
        self.assertIsNotNone(self.doc.find_section("tools"))
        self.assertIsNotNone(self.doc.find_section("TOOLS"))
        self.assertIsNone(self.doc.find_section("Nope"))

    def test_license_section_keeps_prose(self):
        section = self.doc.find_section("License")
        self.assertEqual(section.entry_lists(), [])
        self.assertTrue(any(isinstance(block, Text) for block in section.blocks))


class EntryParsingTest(unittest.TestCase):
    def test_plain(self):
        entry, bullet = parse_entry("- [Name](https://x.example) - Description.")
        self.assertEqual(bullet, "-")
        self.assertEqual((entry.name, entry.url), ("Name", "https://x.example"))
        self.assertEqual(entry.description, "Description.")

    def test_without_description(self):
        entry, _ = parse_entry("- [Name](https://x.example)")
        self.assertEqual(entry.description, "")
        self.assertEqual(entry.raw_tail, "")

    def test_image_inside_link_text(self):
        entry, _ = parse_entry("- [![logo](https://i.example/l.png) Name](https://x.example) - D.")
        self.assertEqual(entry.url, "https://x.example")
        self.assertEqual(entry.description, "D.")

    def test_trailing_badge_is_preserved_verbatim(self):
        line = "- [Name](https://x.example) ![badge](https://b.example) stuff"
        entry, _ = parse_entry(line)
        self.assertEqual(entry.description, "")
        self.assertEqual(entry.render(), line)

    def test_not_an_entry(self):
        self.assertIsNone(parse_entry("- just text"))
        self.assertIsNone(parse_entry("not a list item"))

    def test_indent_with_tab(self):
        entry, _ = parse_entry("\t- [Name](https://x.example)")
        self.assertEqual(entry.depth, 1)


if __name__ == "__main__":
    unittest.main()
