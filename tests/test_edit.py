import unittest

from opossum import edit
from opossum.errors import DuplicateError, NotFoundError, OpossumError
from opossum.parser import parse

LIST = """\
# Awesome Possums

> Possums.

## Contents

- [Tools](#tools)
- [Books](#books)

## Tools

- [Alpha](https://alpha.example) - One.
- [Charlie](https://charlie.example) - Three.

## Books

- [Zeta](https://zeta.example) - Last.
- [Beta](https://beta.example) - Second.

## Contributing

Send a pull request.
"""


class AddEntryTest(unittest.TestCase):
    def setUp(self):
        self.doc = parse(LIST)

    def test_inserts_alphabetically_in_a_sorted_list(self):
        edit.add_entry(self.doc, "Tools", "Bravo", "https://bravo.example", "Two.")
        names = [e.name for e in self.doc.find_section("Tools").entries()]
        self.assertEqual(names, ["Alpha", "Bravo", "Charlie"])

    def test_appends_to_an_unsorted_list(self):
        edit.add_entry(self.doc, "Books", "Alpha", "https://alpha-book.example", "A.")
        names = [e.name for e in self.doc.find_section("Books").entries()]
        self.assertEqual(names, ["Zeta", "Beta", "Alpha"])

    def test_sort_can_be_forced(self):
        edit.add_entry(
            self.doc, "Books", "Alpha", "https://alpha-book.example", "A.", sort=True
        )
        names = [e.name for e in self.doc.find_section("Books").entries()]
        self.assertEqual(names, ["Alpha", "Zeta", "Beta"])

    def test_rendered_line(self):
        edit.add_entry(self.doc, "Tools", "Bravo", "https://bravo.example", "Two.")
        self.assertIn("- [Bravo](https://bravo.example) - Two.\n", self.doc.render())

    def test_duplicate_url_is_rejected(self):
        with self.assertRaises(DuplicateError):
            edit.add_entry(self.doc, "Tools", "Other", "https://alpha.example", "Dup.")

    def test_duplicate_url_can_be_allowed(self):
        edit.add_entry(
            self.doc, "Tools", "Other", "https://alpha.example", "Dup.", allow_duplicate=True
        )
        self.assertEqual(len(self.doc.find_section("Tools").entries()), 3)

    def test_unknown_section(self):
        with self.assertRaises(NotFoundError):
            edit.add_entry(self.doc, "Nope", "X", "https://x.example")

    def test_creates_the_section_on_demand(self):
        section, _ = edit.add_entry(
            self.doc, "Videos", "X", "https://x.example", "X.", create_section=True
        )
        self.assertEqual(section.title, "Videos")
        rendered = self.doc.render()
        self.assertIn("## Videos\n\n- [X](https://x.example) - X.\n", rendered)
        self.assertLess(rendered.index("## Videos"), rendered.index("## Contributing"))

    def test_adding_to_an_empty_section(self):
        edit.add_section(self.doc, "Videos")
        edit.add_entry(self.doc, "Videos", "X", "https://x.example", "X.")
        self.assertIn("## Videos\n\n- [X](https://x.example) - X.\n", self.doc.render())


class RemoveEntryTest(unittest.TestCase):
    def setUp(self):
        self.doc = parse(LIST)

    def test_remove_by_url(self):
        removed = edit.remove_entry(self.doc, "https://alpha.example")
        self.assertEqual([e.name for e in removed], ["Alpha"])
        self.assertNotIn("alpha.example", self.doc.render())

    def test_remove_by_name(self):
        edit.remove_entry(self.doc, "charlie")
        self.assertEqual([e.name for e in self.doc.find_section("Tools").entries()], ["Alpha"])

    def test_removes_nested_children(self):
        doc = parse(
            "# A\n\n## S\n\n- [P](https://p.example) - P.\n"
            "  - [C](https://c.example) - C.\n- [Q](https://q.example) - Q.\n"
        )
        removed = edit.remove_entry(doc, "https://p.example")
        self.assertEqual([e.name for e in removed], ["P", "C"])
        self.assertEqual([e.name for e in doc.find_section("S").entries()], ["Q"])

    def test_removing_the_last_entry_leaves_one_blank_line(self):
        doc = parse("# A\n\n## S\n\n- [P](https://p.example) - P.\n\n## T\n\nText.\n")
        edit.remove_entry(doc, "https://p.example")
        self.assertEqual(doc.render(), "# A\n\n## S\n\n## T\n\nText.\n")

    def test_unknown_entry(self):
        with self.assertRaises(NotFoundError):
            edit.remove_entry(self.doc, "https://nope.example")


class SectionTest(unittest.TestCase):
    def setUp(self):
        self.doc = parse(LIST)

    def test_add_after(self):
        edit.add_section(self.doc, "Videos", after="Tools")
        titles = [s.title for s in self.doc.content_sections()]
        self.assertEqual(titles, ["Tools", "Videos", "Books", "Contributing"])

    def test_add_before(self):
        edit.add_section(self.doc, "Videos", before="Tools")
        titles = [s.title for s in self.doc.content_sections()]
        self.assertEqual(titles, ["Videos", "Tools", "Books", "Contributing"])

    def test_add_after_places_subsections_correctly(self):
        edit.add_section(self.doc, "CLI", level=3, after="Tools")
        edit.add_section(self.doc, "Videos", after="Tools")
        titles = [s.title for s in self.doc.content_sections()]
        self.assertEqual(titles, ["Tools", "CLI", "Videos", "Books", "Contributing"])

    def test_add_duplicate(self):
        with self.assertRaises(DuplicateError):
            edit.add_section(self.doc, "tools")

    def test_remove_needs_force_when_not_empty(self):
        with self.assertRaises(OpossumError):
            edit.remove_section(self.doc, "Tools")
        edit.remove_section(self.doc, "Tools", force=True)
        self.assertIsNone(self.doc.find_section("Tools"))

    def test_remove_takes_subsections_with_it(self):
        edit.add_section(self.doc, "CLI", level=3, after="Tools")
        edit.remove_section(self.doc, "Tools", force=True)
        self.assertIsNone(self.doc.find_section("CLI"))
        self.assertIsNotNone(self.doc.find_section("Books"))

    def test_rename(self):
        edit.rename_section(self.doc, "Tools", "Utilities")
        self.assertIn("## Utilities", self.doc.render())
        self.assertIsNone(self.doc.find_section("Tools"))

    def test_rename_to_existing(self):
        with self.assertRaises(DuplicateError):
            edit.rename_section(self.doc, "Tools", "Books")


class NormalizeTest(unittest.TestCase):
    def test_sorting_keeps_children_with_parents(self):
        doc = parse(
            "# A\n\n## S\n\n- [Z](https://z.example) - Z.\n"
            "  - [Zc](https://zc.example) - Child.\n- [A](https://a.example) - A.\n"
        )
        edit.sort_entries(doc)
        self.assertEqual(
            [e.name for e in doc.find_section("S").entries()], ["A", "Z", "Zc"]
        )

    def test_normalize_fixes_bullets_separators_and_whitespace(self):
        doc = parse("# A   \n\n## S\n\n* [X](https://x.example)   —   Dash.  \n")
        edit.normalize(doc)
        self.assertEqual(doc.render(), "# A\n\n## S\n\n- [X](https://x.example) - Dash.\n")

    def test_normalize_collapses_long_blank_runs(self):
        doc = parse("# A\n\n## S\n\n\n\n\nText.\n")
        edit.normalize(doc)
        self.assertEqual(doc.render(), "# A\n\n## S\n\nText.\n")

    def test_normalize_is_idempotent(self):
        doc = parse(LIST)
        edit.normalize(doc, sort=True)
        once = doc.render()
        doc = parse(once)
        edit.normalize(doc, sort=True)
        self.assertEqual(doc.render(), once)

    def test_normalize_ends_the_file_with_one_newline(self):
        doc = parse("# A\n\n## S\n\n- [X](https://x.example) - X.\n\n\n")
        edit.normalize(doc)
        self.assertTrue(doc.render().endswith("- [X](https://x.example) - X.\n"))


if __name__ == "__main__":
    unittest.main()
