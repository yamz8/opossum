import os
import unittest
from pathlib import Path

from opossum.invariants import check, check_file

from tests.generator import document

CORPUS = Path(__file__).parent / "corpus"
FUZZ_SEEDS = int(os.environ.get("OPOSSUM_FUZZ_SEEDS", "250"))


class CorpusTest(unittest.TestCase):
    """Every fixture must satisfy every invariant."""

    def test_corpus_is_not_empty(self):
        self.assertTrue(list(CORPUS.glob("*.md")))

    def test_fixtures(self):
        for path in sorted(CORPUS.glob("*.md")):
            with self.subTest(fixture=path.name):
                violations = check_file(path)
                self.assertEqual([str(v) for v in violations], [])


class FuzzTest(unittest.TestCase):
    """Generated documents must satisfy the same invariants.

    Seeds are deterministic: a failure names the seed, and
    ``python -c "from tests.generator import document; print(document(N))"``
    reproduces the exact input.
    """

    def test_generated_documents(self):
        failures = []
        for seed in range(FUZZ_SEEDS):
            violations = check(document(seed))
            if violations:
                failures.append((seed, [str(v) for v in violations]))
        self.assertEqual(failures, [])

    def test_generator_is_deterministic(self):
        self.assertEqual(document(7), document(7))
        self.assertNotEqual(document(7), document(8))

    def test_generator_produces_entries(self):
        with_entries = sum(1 for seed in range(50) if "](https://" in document(seed))
        self.assertGreater(with_entries, 40)


class ViolationReportingTest(unittest.TestCase):
    """The checker must actually catch a broken invariant, not just pass."""

    def test_detects_a_round_trip_failure(self):
        from opossum import parser

        original = parser.parse_entry
        try:
            # Simulate a lossy parser: drop entry descriptions.
            def lossy(line, lineno=0):
                parsed = original(line, lineno)
                if parsed is not None:
                    parsed[0].description = ""
                return parsed

            parser.parse_entry = lossy
            violations = check("# A\n\n## S\n\n- [X](https://x.example) - Gone.\n")
            self.assertEqual([v.invariant for v in violations], ["round-trip"])
        finally:
            parser.parse_entry = original

    def test_clean_document_has_no_violations(self):
        self.assertEqual(check("# Awesome A\n\n> A list.\n\n## S\n\n- [X](https://x.example) - X.\n"), [])


if __name__ == "__main__":
    unittest.main()
