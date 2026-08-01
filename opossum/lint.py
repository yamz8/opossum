"""Awesome list linting.

The rules follow the conventions from the awesome list manifesto
(https://github.com/sindresorhus/awesome/blob/main/awesome.md) and mirror the
subset of ``awesome-lint`` that can be checked without network access.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .edit import is_sorted
from .model import Document, Entry, Section
from .slug import Slugger, heading_text
from .toc import build_toc

ERROR = "error"
WARNING = "warning"

BADGE_MARKERS = ("sindresorhus/awesome", "awesome.re")
SENTENCE_END = (".", "!", "?")


@dataclass
class Issue:
    rule: str
    severity: str
    message: str
    line: int = 0

    def format(self, path: str | None = None) -> str:
        location = f"{path}:{self.line}" if path else f"line {self.line}"
        if not self.line:
            location = path or "-"
        return f"{location}: {self.severity}: {self.message} ({self.rule})"


def lint(
    doc: Document,
    text: str | None = None,
    root: Path | None = None,
) -> list[Issue]:
    """Run every rule and return the issues found, in source order."""
    issues: list[Issue] = []
    issues += _check_title(doc)
    issues += _check_description(doc)
    issues += _check_headings(doc)
    issues += _check_toc(doc)
    issues += _check_entries(doc)
    issues += _check_anchors(doc)
    if text is not None:
        issues += _check_whitespace(text)
    if root is not None:
        issues += _check_files(root)
    issues.sort(key=lambda issue: (issue.line, issue.rule))
    return issues


def has_errors(issues: list[Issue]) -> bool:
    return any(issue.severity == ERROR for issue in issues)


# -- rules ---------------------------------------------------------------


def _check_title(doc: Document) -> list[Issue]:
    section = doc.title_section
    if section is None:
        # Some lists open with an HTML logo block instead of a heading, which
        # is unusual but valid, so do not fail the whole lint over it.
        html_header = any("<" in line for line in doc.preamble)
        return [
            Issue(
                "title",
                WARNING if html_header else ERROR,
                "no '# Title' heading, so the title and description cannot be checked"
                if html_header
                else "missing a top level '# Title' heading",
                1,
            )
        ]
    issues = []
    if doc.sections[0] is not section:
        issues.append(
            Issue("title", ERROR, "the '# Title' heading must come first", section.line)
        )
    title = heading_text(section.title)
    if not title:
        issues.append(Issue("title", ERROR, "the title is empty", section.line))
    elif not title.lower().startswith("awesome"):
        issues.append(
            Issue(
                "title-format",
                WARNING,
                f"awesome list titles usually start with 'Awesome', got {title!r}",
                section.line,
            )
        )
    if not any(marker in section.raw_heading for marker in BADGE_MARKERS):
        issues.append(
            Issue(
                "awesome-badge",
                WARNING,
                "the title should carry the awesome badge: "
                "[![Awesome](https://awesome.re/badge.svg)](https://awesome.re)",
                section.line,
            )
        )
    return issues


def _check_description(doc: Document) -> list[Issue]:
    section = doc.title_section
    if section is None:
        return []
    description = doc.description
    if not description:
        return [
            Issue(
                "description",
                ERROR,
                "add a '> one line description' blockquote below the title",
                section.line,
            )
        ]
    issues = []
    if description[0].islower():
        issues.append(
            Issue("description", WARNING, "the description should start with a capital letter", section.line)
        )
    if not description.endswith(SENTENCE_END):
        issues.append(
            Issue("description", WARNING, "the description should end with punctuation", section.line)
        )
    return issues


def _check_headings(doc: Document) -> list[Issue]:
    """Flag headings that repeat inside the same parent section.

    Repeating a subsection name under different parents ("Testing" below two
    different languages, say) is normal in large lists, so only collisions
    that share a parent are reported.
    """
    issues = []
    seen: dict[tuple[str, str], Section] = {}
    parents: dict[int, str] = {}
    stack: list[Section] = []
    for section in doc.sections:
        if section.level < 2:
            continue
        while stack and stack[-1].level >= section.level:
            stack.pop()
        parents[id(section)] = heading_text(stack[-1].title).lower() if stack else ""
        stack.append(section)

        key = (parents[id(section)], heading_text(section.title).lower())
        if key in seen:
            issues.append(
                Issue(
                    "heading-duplicate",
                    ERROR,
                    f"duplicate heading {heading_text(section.title)!r}, "
                    f"first seen on line {seen[key].line}",
                    section.line,
                )
            )
        else:
            seen[key] = section
    return issues


def _check_toc(doc: Document) -> list[Issue]:
    section = doc.toc_section()
    content = doc.content_sections()
    if section is None:
        if len(content) >= 2:
            return [
                Issue(
                    "toc",
                    ERROR,
                    "missing a '## Contents' section",
                    doc.sections[0].line if doc.sections else 1,
                )
            ]
        return []
    # Real lists curate their table of contents: some list the title or the
    # footer sections, some deliberately leave sections out.  So check that
    # every section is reachable and that the order follows the document,
    # rather than demanding the exact output of 'opossum toc'.
    issues = []
    wanted = build_toc(doc)
    listed = [entry.url for entry in section.entries()]
    missing = [entry for entry in wanted.entries if entry.url not in listed]
    for entry in missing:
        issues.append(
            Issue(
                "toc",
                WARNING,
                f"{entry.name!r} is missing from the table of contents, run 'opossum toc'",
                section.line,
            )
        )
    positions = [listed.index(entry.url) for entry in wanted.entries if entry.url in listed]
    if any(a > b for a, b in zip(positions, positions[1:])):
        issues.append(
            Issue(
                "toc",
                WARNING,
                "the table of contents is not in document order, run 'opossum toc'",
                section.line,
            )
        )
    return issues


def _check_entries(doc: Document) -> list[Issue]:
    issues = []
    urls: dict[str, tuple[str, Entry]] = {}
    names: dict[tuple[str, str], Entry] = {}
    for section in doc.content_sections():
        title = heading_text(section.title)
        for entry_list in section.entry_lists():
            if not is_sorted(entry_list.entries):
                issues.append(
                    Issue(
                        "entry-sorted",
                        WARNING,
                        f"entries under {heading_text(section.title)!r} are not "
                        "alphabetically sorted, run 'opossum fmt --sort'",
                        entry_list.entries[0].line if entry_list.entries else section.line,
                    )
                )
        for entry in section.entries():
            issues += _check_entry(entry)
            if entry.url.startswith("#"):
                continue
            if entry.url in urls:
                # Listing one project under two categories is a judgement
                # call; listing it twice in the same one is a mistake.
                first_section, first = urls[entry.url]
                same_section = first_section == title
                issues.append(
                    Issue(
                        "entry-duplicate",
                        ERROR if same_section else WARNING,
                        f"duplicate link {entry.url}, first seen on line {first.line}"
                        + ("" if same_section else f" under {first_section!r}"),
                        entry.line,
                    )
                )
            else:
                urls[entry.url] = (title, entry)
            key = (title, entry.name.strip().lower())
            if key in names and names[key].url != entry.url:
                issues.append(
                    Issue(
                        "entry-duplicate-name",
                        WARNING,
                        f"another entry in this section is also called {entry.name!r} "
                        f"(line {names[key].line})",
                        entry.line,
                    )
                )
            else:
                names[key] = entry
    return issues


def _check_entry(entry: Entry) -> list[Issue]:
    issues = []
    label = entry.name.strip() or entry.url
    if not entry.name.strip():
        issues.append(Issue("entry-format", ERROR, "entry has an empty link text", entry.line))
    if not entry.url.strip():
        issues.append(Issue("entry-format", ERROR, f"{label!r} has an empty link", entry.line))
    if entry.raw_tail:
        issues.append(
            Issue(
                "entry-format",
                WARNING,
                f"{label!r} should read '- [Name](url) - Description.'",
                entry.line,
            )
        )
    elif not entry.description:
        issues.append(
            Issue("entry-description", WARNING, f"{label!r} has no description", entry.line)
        )
    else:
        description = entry.description.strip()
        if description[0].islower():
            issues.append(
                Issue(
                    "entry-description",
                    WARNING,
                    f"the description of {label!r} should start with a capital letter",
                    entry.line,
                )
            )
        if not description.endswith(SENTENCE_END):
            issues.append(
                Issue(
                    "entry-description",
                    WARNING,
                    f"the description of {label!r} should end with punctuation",
                    entry.line,
                )
            )
    if entry.url.startswith("http://"):
        issues.append(
            Issue("entry-url", WARNING, f"{label!r} uses http, prefer https", entry.line)
        )
    if "utm_" in entry.url:
        issues.append(
            Issue("entry-url", WARNING, f"{label!r} has tracking parameters in its URL", entry.line)
        )
    return issues


def _check_anchors(doc: Document) -> list[Issue]:
    slugger = Slugger()
    anchors = {slugger.slug(section.title) for section in doc.sections}
    issues = []
    for section in doc.sections:
        for entry in section.entries():
            if not entry.url.startswith("#"):
                continue
            if entry.url[1:] not in anchors:
                issues.append(
                    Issue(
                        "dead-anchor",
                        ERROR,
                        f"{entry.url} does not match any heading",
                        entry.line,
                    )
                )
    return issues


def _check_whitespace(text: str) -> list[Issue]:
    issues = []
    lines = text.split("\n")
    for lineno, line in enumerate(lines, start=1):
        if line != line.rstrip():
            issues.append(Issue("whitespace", WARNING, "trailing whitespace", lineno))
    if text and not text.endswith("\n"):
        issues.append(Issue("whitespace", WARNING, "no newline at end of file", len(lines)))
    elif text.endswith("\n\n"):
        issues.append(Issue("whitespace", WARNING, "blank line at end of file", len(lines)))
    return issues


def _check_files(root: Path) -> list[Issue]:
    issues = []
    names = {path.name.lower() for path in root.iterdir()} if root.is_dir() else set()
    if not any(name.startswith("license") for name in names):
        issues.append(Issue("license", WARNING, "no license file next to the list", 0))
    if not any(name.startswith("contributing") for name in names):
        issues.append(
            Issue("contributing", WARNING, "no contributing guide next to the list", 0)
        )
    return issues
