"""The properties every opossum operation must preserve.

These are the checks opossum runs against itself: on the test corpus, on
randomly generated documents, and on any real list you point it at.  They are
importable (rather than living in the tests) so that a failure can be
reproduced from a shell against a real file.
"""

from __future__ import annotations

from dataclasses import dataclass

from . import edit, lint as lint_mod
from .model import Document
from .parser import parse
from .toc import update_toc


@dataclass
class Violation:
    """One broken invariant, with enough context to reproduce it."""

    invariant: str
    detail: str

    def __str__(self) -> str:
        return f"{self.invariant}: {self.detail}"


def _first_difference(left: str, right: str) -> str:
    left_lines, right_lines = left.split("\n"), right.split("\n")
    for i, (a, b) in enumerate(zip(left_lines, right_lines), start=1):
        if a != b:
            return f"line {i}\n  before: {a!r}\n   after: {b!r}"
    if len(left_lines) != len(right_lines):
        return f"line count {len(left_lines)} -> {len(right_lines)}"
    return "documents differ"


def _entry_set(doc: Document) -> set:
    return {(entry.name, entry.url) for _, entry in doc.entries()}


def check(text: str) -> list[Violation]:
    """Run every invariant against ``text`` and return what failed."""
    violations: list[Violation] = []

    def fail(name: str, detail: str) -> None:
        violations.append(Violation(name, detail))

    # 1. Parsing and rendering an untouched document changes nothing.
    doc = parse(text)
    rendered = doc.render()
    if rendered != text:
        fail("round-trip", _first_difference(text, rendered))
        # Everything below builds on the parse being faithful.
        return violations

    original_entries = _entry_set(doc)

    # 2. Formatting is idempotent.
    once = parse(text)
    edit.normalize(once)
    formatted = once.render()
    twice = parse(formatted)
    edit.normalize(twice)
    if twice.render() != formatted:
        fail("fmt-idempotent", _first_difference(formatted, twice.render()))

    # 3. Formatting is itself parseable and loses no entries.
    reparsed = parse(formatted)
    if reparsed.render() != formatted:
        fail("fmt-round-trip", _first_difference(formatted, reparsed.render()))
    if _entry_set(reparsed) != original_entries:
        lost = original_entries - _entry_set(reparsed)
        gained = _entry_set(reparsed) - original_entries
        fail("fmt-preserves-entries", f"lost={sorted(lost)} gained={sorted(gained)}")

    # 4. Sorting preserves the set of entries too.
    sorted_doc = parse(text)
    edit.sort_entries(sorted_doc)
    if _entry_set(sorted_doc) != original_entries:
        fail("sort-preserves-entries", "the entry set changed while sorting")
    if sorted_doc.render() != parse(sorted_doc.render()).render():
        fail("sort-round-trip", "sorting produced markdown that does not round-trip")

    # 5. Rebuilding the table of contents twice is a no-op the second time.
    toc_doc = parse(text)
    update_toc(toc_doc)
    after_first = toc_doc.render()
    if update_toc(toc_doc) or toc_doc.render() != after_first:
        fail("toc-stable", _first_difference(after_first, toc_doc.render()))

    # 6. A rebuilt table of contents never points at a heading that is gone.
    if toc_doc.toc_section() is not None:
        anchors = {issue.rule for issue in lint_mod.lint(toc_doc)}
        if "dead-anchor" in anchors:
            fail("toc-anchors", "a generated table of contents entry has no heading")

    # 7. Adding an entry and removing it again restores the document.  This is
    #    checked on formatted input: on a document with stray blank runs the
    #    edit necessarily tidies as it goes, and that is 'fmt' behaviour, not
    #    an editing bug.
    for title in [s.title for s in reparsed.content_sections() if s.level >= 2]:
        edited = parse(formatted)
        if edited.find_section(title) is None:  # duplicate headings collide
            continue
        # The same sequence 'opossum add' and 'opossum rm' perform.
        edit.add_entry(edited, title, "Opossum Probe", "https://probe.invalid", "Probe.")
        edit.normalize_trailing(edited)
        edit.remove_entry(edited, "https://probe.invalid")
        edit.normalize_trailing(edited)
        if edited.render() != formatted:
            fail(
                "add-remove-round-trip",
                f"section {title!r}: {_first_difference(formatted, edited.render())}",
            )
            break

    # 8. Linting never raises and never reports a line outside the document.
    line_count = len(text.split("\n"))
    for issue in lint_mod.lint(doc, text=text):
        if issue.line < 0 or issue.line > line_count:
            fail("lint-line-numbers", f"{issue.rule} reported line {issue.line}")
            break

    return violations


def check_file(path) -> list[Violation]:
    from pathlib import Path

    return check(Path(path).read_text(encoding="utf-8"))
