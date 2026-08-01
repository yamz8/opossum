import unittest
from unittest import mock

from opossum import github, links
from opossum.model import Entry


class ParseRepoUrlTest(unittest.TestCase):
    def test_accepts_repository_urls(self):
        for url in (
            "https://github.com/yamz8/opossum",
            "https://github.com/yamz8/opossum/",
            "https://www.github.com/yamz8/opossum",
            "http://github.com/yamz8/opossum.git",
        ):
            self.assertEqual(github.parse_repo_url(url), ("yamz8", "opossum"), url)

    def test_rejects_other_urls(self):
        for url in (
            "https://github.com/yamz8",
            "https://github.com/yamz8/opossum/issues",
            "https://example.com/yamz8/opossum",
        ):
            self.assertIsNone(github.parse_repo_url(url), url)


class SentenceTest(unittest.TestCase):
    def test_shapes_a_description(self):
        self.assertEqual(github.as_sentence("a cli  for lists"), "A cli for lists.")
        self.assertEqual(github.as_sentence("Already done!"), "Already done!")
        self.assertEqual(github.as_sentence(""), "")


class CheckableTest(unittest.TestCase):
    def test_only_absolute_http_links(self):
        self.assertTrue(links.checkable(Entry("A", "https://a.example")))
        self.assertTrue(links.checkable(Entry("A", "http://a.example")))
        self.assertFalse(links.checkable(Entry("A", "#anchor")))
        self.assertFalse(links.checkable(Entry("A", "mailto:a@example.com")))
        self.assertFalse(links.checkable(Entry("A", "contributing.md")))
        self.assertFalse(links.checkable(Entry("A", "")))


class CheckEntriesTest(unittest.TestCase):
    def test_results_keep_input_order_and_skip_unreachable_kinds(self):
        pairs = [
            ("Tools", Entry("A", "https://a.example")),
            ("Tools", Entry("Anchor", "#tools")),
            ("Tools", Entry("B", "https://b.example")),
        ]
        with mock.patch.object(links, "check_url", side_effect=[(200, ""), (None, "timed out")]):
            results = links.check_entries(pairs, concurrency=1)
        self.assertEqual([result.entry.name for result in results], ["A", "B"])
        self.assertTrue(results[0].ok)
        self.assertFalse(results[1].ok)
        self.assertEqual(results[1].label, "timed out")

    def test_no_links(self):
        self.assertEqual(links.check_entries([]), [])


if __name__ == "__main__":
    unittest.main()
