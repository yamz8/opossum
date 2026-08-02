"""Markdown -> :class:`Document` parsing.

The parser only understands the parts of markdown an awesome list is made of:
headings and link list items.  Every other line is preserved verbatim so that
parse + render round-trips exactly.
"""

from __future__ import annotations

import re
from pathlib import Path

from .model import Document, Entry, EntryList, Section, Text

HEADING_RE = re.compile(r"^(#{1,6})[ \t]+(.*?)[ \t]*$")
BULLET_RE = re.compile(r"^(?P<indent>[ \t]*)(?P<bullet>[-*+])(?P<gap>[ \t]+)(?P<rest>.*)$")
SEPARATOR_RE = re.compile(r"^([ \t]*[-–—:][ \t]+)(.*)$")
FENCE_RE = re.compile(r"^[ \t]*(```|~~~)")


def _split_link(text: str) -> tuple[str, str, str] | None:
    """Split ``[name](url)tail`` honouring nested brackets and parens."""
    if not text.startswith("["):
        return None
    depth = 0
    name_end = -1
    for i, char in enumerate(text):
        if char == "[":
            depth += 1
        elif char == "]":
            depth -= 1
            if depth == 0:
                name_end = i
                break
    if name_end < 0 or text[name_end + 1 : name_end + 2] != "(":
        return None
    depth = 0
    url_end = -1
    for i in range(name_end + 1, len(text)):
        char = text[i]
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                url_end = i
                break
    if url_end < 0:
        return None
    return text[1:name_end], text[name_end + 2 : url_end], text[url_end + 1 :]


def _split_link_title(url: str) -> tuple[str, str]:
    """Split an inline link title: ``https://x "Title"`` -> (url, title)."""
    url = url.strip()
    match = re.match(r'^(\S+)\s+"([^"]*)"$', url)
    if match:
        return match.group(1), match.group(2)
    return url, ""


def parse_entry(line: str, lineno: int = 0) -> tuple[Entry, str] | None:
    """Parse a list item into an :class:`Entry` and its bullet character."""
    match = BULLET_RE.match(line)
    if not match:
        return None
    parts = _split_link(match.group("rest"))
    if parts is None:
        return None
    name, url, tail = parts
    url, link_title = _split_link_title(url)
    entry = Entry(
        name=name,
        url=url,
        indent=match.group("indent"),
        bullet=match.group("bullet"),
        gap=match.group("gap"),
        link_title=link_title,
        line=lineno,
    )
    sep_match = SEPARATOR_RE.match(tail)
    if sep_match and sep_match.group(2).strip():
        # Keep the description verbatim, trailing spaces included, so that
        # parsing and rendering round-trips; 'opossum fmt' is what trims them.
        entry.separator = sep_match.group(1)
        entry.description = sep_match.group(2)
    elif tail.strip():
        entry.raw_tail = tail
    return entry, match.group("bullet")


def parse(text: str, path: str | None = None) -> Document:
    """Parse markdown into a :class:`Document`."""
    trailing_newline = text.endswith("\n")
    body = text[:-1] if trailing_newline else text
    lines = body.split("\n") if body else []

    doc = Document(trailing_newline=trailing_newline, path=path)
    current: Section | None = None
    in_fence = False

    def push_text(line: str) -> None:
        target = current.blocks if current is not None else None
        if target is None:
            doc.preamble.append(line)
            return
        if target and isinstance(target[-1], Text):
            target[-1].lines.append(line)
        else:
            target.append(Text([line]))

    for lineno, line in enumerate(lines, start=1):
        if FENCE_RE.match(line):
            in_fence = not in_fence
            push_text(line)
            continue
        if in_fence:
            push_text(line)
            continue

        heading = HEADING_RE.match(line)
        if heading:
            current = Section(
                level=len(heading.group(1)),
                title=heading.group(2),
                raw_heading=line,
                line=lineno,
            )
            doc.sections.append(current)
            continue

        parsed = parse_entry(line, lineno)
        if parsed is not None and current is not None:
            entry, bullet = parsed
            blocks = current.blocks
            if blocks and isinstance(blocks[-1], EntryList):
                blocks[-1].entries.append(entry)
            else:
                blocks.append(EntryList([entry], bullet=bullet))
            continue

        push_text(line)

    return doc


def parse_file(path) -> Document:
    path = Path(path)
    return parse(path.read_text(encoding="utf-8"), path=str(path))
