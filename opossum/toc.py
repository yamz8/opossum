"""Table of contents generation."""

from __future__ import annotations

from .model import Document, Entry, EntryList, Section, Text
from .slug import Slugger, heading_text

DEFAULT_EXCLUDED = (
    "contents",
    "table of contents",
    "contributing",
    "contribute",
    "license",
    "licence",
    "code of conduct",
    "footnotes",
    "related lists",
    "acknowledgements",
    "acknowledgments",
)


def _anchors(doc: Document) -> dict[int, str]:
    """Map ``id(section)`` to the anchor GitHub would assign it."""
    slugger = Slugger()
    return {id(section): slugger.slug(section.title) for section in doc.sections}


ALWAYS_EXCLUDED = ("contents", "table of contents")


def infer_excluded(doc: Document) -> tuple[str, ...]:
    """Work out whether this list lists Contributing/License in its ToC.

    Both conventions are common, so follow whichever the list already uses
    instead of rewriting it on every run.
    """
    section = doc.toc_section()
    if section is None:
        return DEFAULT_EXCLUDED
    anchors = _anchors(doc)
    footer_anchors = {
        anchors[id(s)]
        for s in doc.sections
        if s.level >= 2 and heading_text(s.title).strip().lower() in DEFAULT_EXCLUDED
    }
    listed = {entry.url.lstrip("#") for entry in section.entries()}
    if footer_anchors & listed:
        return ALWAYS_EXCLUDED
    return DEFAULT_EXCLUDED


def toc_sections(
    doc: Document,
    max_level: int = 3,
    excluded: tuple[str, ...] = DEFAULT_EXCLUDED,
) -> list[Section]:
    """Sections that belong in the table of contents."""
    result = []
    for section in doc.sections:
        if section.level < 2 or section.level > max_level:
            continue
        if heading_text(section.title).strip().lower() in excluded:
            continue
        result.append(section)
    return result


def build_toc(
    doc: Document,
    max_level: int = 3,
    excluded: tuple[str, ...] | None = None,
) -> EntryList:
    """Build the entry list a correct table of contents would contain."""
    if excluded is None:
        excluded = infer_excluded(doc)
    anchors = _anchors(doc)
    entries = [
        Entry(
            name=heading_text(section.title),
            url=f"#{anchors[id(section)]}",
            indent="  " * (section.level - 2),
        )
        for section in toc_sections(doc, max_level=max_level, excluded=excluded)
    ]
    return EntryList(entries)


def update_toc(
    doc: Document,
    max_level: int = 3,
    excluded: tuple[str, ...] | None = None,
) -> bool:
    """Rewrite the ToC section in place.  Returns True if anything changed."""
    section = doc.toc_section()
    if section is None:
        return False
    wanted = build_toc(doc, max_level=max_level, excluded=excluded)
    lists = section.entry_lists()
    if lists:
        current = lists[0]
        if current.render() == wanted.render():
            return False
        current.entries = wanted.entries
        for extra in lists[1:]:
            extra.entries = []
        return True
    if not wanted.entries:
        return False
    blocks = section.blocks
    trailing = _strip_trailing_blanks(blocks)
    if not blocks:
        blocks.append(Text([""]))
    blocks.append(wanted)
    blocks.append(Text([""] * max(trailing, 1)))
    return True


def _strip_trailing_blanks(blocks: list) -> int:
    """Drop blank lines at the end of ``blocks``, returning how many were removed."""
    removed = 0
    while blocks:
        block = blocks[-1]
        if not isinstance(block, Text):
            break
        while block.lines and not block.lines[-1].strip():
            block.lines.pop()
            removed += 1
        if block.lines:
            break
        blocks.pop()
    return removed
