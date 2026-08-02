"""Data model for an awesome list document.

The model is deliberately lossless: parsing a README and rendering it back
without changes must produce byte-identical output.  Anything the parser does
not understand is kept verbatim in :class:`Text` blocks or in an entry's
``raw_tail``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterator, Optional, Union

DEFAULT_SEPARATOR = " - "

TOC_TITLES = {"contents", "table of contents"}
# Titles that only mean "table of contents" when the section is a list of
# anchor links, since a list could also have a real section named this way.
SOFT_TOC_TITLES = {"categories", "index", "overview"}


@dataclass
class Entry:
    """A single ``- [Name](url) - Description.`` list item."""

    name: str
    url: str
    description: str = ""
    indent: str = ""
    separator: str = DEFAULT_SEPARATOR
    raw_tail: str = ""
    bullet: str = "-"
    gap: str = " "
    link_title: str = ""
    line: int = 0

    @property
    def depth(self) -> int:
        """Nesting depth, two spaces (or one tab) per level."""
        return len(self.indent.replace("\t", "  ")) // 2

    def render(self, bullet: str | None = None) -> str:
        bullet = bullet or self.bullet
        url = f'{self.url} "{self.link_title}"' if self.link_title else self.url
        line = f"{self.indent}{bullet}{self.gap}[{self.name}]({url})"
        if self.raw_tail:
            return line + self.raw_tail
        if self.description:
            return line + self.separator + self.description
        return line

    def sort_key(self) -> str:
        return self.name.strip().lower()


@dataclass
class Text:
    """A run of lines that is not a list of entries."""

    lines: list[str] = field(default_factory=list)

    def render(self) -> list[str]:
        return list(self.lines)


@dataclass
class EntryList:
    """A contiguous run of entry list items."""

    entries: list[Entry] = field(default_factory=list)
    bullet: str = "-"

    def render(self) -> list[str]:
        return [entry.render() for entry in self.entries]


Block = Union[Text, EntryList]


@dataclass
class Section:
    """A heading and everything up to the next heading."""

    level: int
    title: str
    raw_heading: str
    blocks: list[Block] = field(default_factory=list)
    line: int = 0

    @property
    def is_toc(self) -> bool:
        if self.level < 2:
            return False
        from .slug import heading_text

        title = heading_text(self.title).lower()
        if title in TOC_TITLES:
            return True
        if title not in SOFT_TOC_TITLES:
            return False
        entries = self.entries()
        return bool(entries) and all(entry.url.startswith("#") for entry in entries)

    def entry_lists(self) -> list[EntryList]:
        return [block for block in self.blocks if isinstance(block, EntryList)]

    def entries(self) -> list[Entry]:
        return [entry for block in self.entry_lists() for entry in block.entries]

    def render(self) -> list[str]:
        lines = [self.raw_heading]
        for block in self.blocks:
            lines.extend(block.render())
        return lines


@dataclass
class Document:
    """A parsed awesome list."""

    preamble: list[str] = field(default_factory=list)
    sections: list[Section] = field(default_factory=list)
    trailing_newline: bool = True
    path: Optional[str] = None

    # -- lookups ---------------------------------------------------------

    @property
    def title_section(self) -> Optional[Section]:
        for section in self.sections:
            if section.level == 1:
                return section
        return None

    @property
    def title(self) -> str:
        section = self.title_section
        return section.title if section else ""

    @property
    def description(self) -> str:
        """The ``> one-line description`` blockquote below the title."""
        for line in self._header_lines():
            if line.startswith(">"):
                return line.lstrip("> ").strip()
        return ""

    def _header_lines(self) -> Iterator[str]:
        section = self.title_section
        if section is None:
            return
        for block in section.blocks:
            if isinstance(block, Text):
                yield from block.lines

    def toc_section(self) -> Optional[Section]:
        for section in self.sections:
            if section.is_toc:
                return section
        return None

    def content_sections(self) -> list[Section]:
        """Sections that hold entries, i.e. everything but the title and ToC."""
        return [s for s in self.sections if s.level >= 2 and not s.is_toc]

    def find_section(self, name: str) -> Optional[Section]:
        from .slug import slugify

        wanted = name.strip().lower()
        wanted_slug = slugify(name)
        for section in self.sections:
            if section.level < 2:
                continue
            if section.title.strip().lower() == wanted:
                return section
            if slugify(section.title) == wanted_slug:
                return section
        return None

    def entries(self) -> Iterator[tuple[Section, Entry]]:
        for section in self.content_sections():
            for entry in section.entries():
                yield section, entry

    # -- rendering -------------------------------------------------------

    def render(self) -> str:
        lines: list[str] = list(self.preamble)
        for section in self.sections:
            lines.extend(section.render())
        text = "\n".join(lines)
        if self.trailing_newline and text:
            text += "\n"
        return text
