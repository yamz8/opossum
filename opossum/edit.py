"""Structural edits: entries, sections, sorting and formatting."""

from __future__ import annotations

from .errors import DuplicateError, NotFoundError, OpossumError
from .model import DEFAULT_SEPARATOR, Document, Entry, EntryList, Section, Text
from .parser import FENCE_RE
from .slug import heading_text, slugify

FOOTER_TITLES = (
    "contributing",
    "contribute",
    "license",
    "licence",
    "code of conduct",
    "related lists",
    "footnotes",
    "acknowledgements",
    "acknowledgments",
)


# -- entries -------------------------------------------------------------


def _target_list(section: Section) -> EntryList:
    """The entry list new entries go into, creating one if needed."""
    lists = section.entry_lists()
    if lists:
        return lists[-1]
    blocks = section.blocks
    _strip_trailing_blanks(blocks)
    if not blocks:
        blocks.append(Text([""]))
    elif isinstance(blocks[-1], Text) and blocks[-1].lines:
        blocks[-1].lines.append("")  # blank line between prose and the list
    new_list = EntryList([])
    blocks.append(new_list)
    # Exactly one blank line after the list, which prune_empty_lists gives
    # back if the entry is removed again.
    blocks.append(Text([""]))
    return new_list


def _top_level(entries: list[Entry]) -> list[tuple[int, Entry]]:
    return [(i, e) for i, e in enumerate(entries) if e.depth == 0]


def is_sorted(entries: list[Entry]) -> bool:
    keys = [entry.sort_key() for _, entry in _top_level(entries)]
    return all(a <= b for a, b in zip(keys, keys[1:]))


def find_entries(doc: Document, query: str) -> list[tuple[Section, EntryList, Entry]]:
    """Find entries whose URL or name matches ``query``."""
    wanted = query.strip()
    lowered = wanted.lower()
    matches = []
    for section in doc.content_sections():
        for entry_list in section.entry_lists():
            for entry in entry_list.entries:
                if entry.url == wanted or entry.name.strip().lower() == lowered:
                    matches.append((section, entry_list, entry))
    return matches


def add_entry(
    doc: Document,
    section_name: str,
    name: str,
    url: str,
    description: str = "",
    create_section: bool = False,
    sort: bool | None = None,
    allow_duplicate: bool = False,
) -> tuple[Section, Entry]:
    """Add an entry to ``section_name``."""
    if not allow_duplicate:
        for _, entry in doc.entries():
            if entry.url == url:
                raise DuplicateError(f"{url} is already listed as {entry.name!r}")

    section = doc.find_section(section_name)
    if section is None:
        if not create_section:
            raise NotFoundError(
                f"no section named {section_name!r}; pass --create-section to add it"
            )
        section = add_section(doc, section_name)

    entry_list = _target_list(section)
    entry = Entry(
        name=name.strip(),
        url=url.strip(),
        description=description.strip(),
        bullet=entry_list.bullet,
    )
    should_sort = is_sorted(entry_list.entries) if sort is None else sort
    if should_sort:
        index = len(entry_list.entries)
        for i, existing in _top_level(entry_list.entries):
            if existing.sort_key() > entry.sort_key():
                index = i
                break
        entry_list.entries.insert(index, entry)
    else:
        entry_list.entries.append(entry)
    return section, entry


def remove_entry(doc: Document, query: str) -> list[Entry]:
    """Remove the entry matching ``query`` along with its nested children."""
    matches = find_entries(doc, query)
    if not matches:
        raise NotFoundError(f"no entry matching {query!r}")
    if len({id(entry) for _, _, entry in matches}) > 1:
        names = ", ".join(f"{entry.name} ({entry.url})" for _, _, entry in matches)
        raise DuplicateError(f"{query!r} matches several entries: {names}")

    _, entry_list, entry = matches[0]
    index = entry_list.entries.index(entry)
    end = index + 1
    while end < len(entry_list.entries) and entry_list.entries[end].depth > entry.depth:
        end += 1
    removed = entry_list.entries[index:end]
    del entry_list.entries[index:end]
    prune_empty_lists(doc)
    return removed


def prune_empty_lists(doc: Document) -> None:
    """Drop entry lists left empty by edits, without stacking blank lines."""
    for section in doc.sections:
        blocks = section.blocks
        for i in range(len(blocks) - 1, -1, -1):
            block = blocks[i]
            if not isinstance(block, EntryList) or block.entries:
                continue
            del blocks[i]
            before = blocks[i - 1] if i > 0 else None
            after = blocks[i] if i < len(blocks) else None
            if isinstance(before, Text) and isinstance(after, Text):
                lines = list(after.lines)
                # The list sat between a blank line and a blank line; joining
                # them keeps one, not two.
                if (
                    before.lines
                    and not before.lines[-1].strip()
                    and lines
                    and not lines[0].strip()
                ):
                    lines.pop(0)
                before.lines.extend(lines)
                del blocks[i]


# -- sections ------------------------------------------------------------


def _strip_trailing_blanks(blocks: list) -> int:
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


def _default_index(doc: Document) -> int:
    """Insert before the trailing Contributing/License style sections."""
    for i, section in enumerate(doc.sections):
        if section.level >= 2 and heading_text(section.title).lower() in FOOTER_TITLES:
            return i
    return len(doc.sections)


def add_section(
    doc: Document,
    title: str,
    level: int = 2,
    after: str | None = None,
    before: str | None = None,
) -> Section:
    """Create a new section and insert it in the document."""
    title = title.strip()
    if doc.find_section(title) is not None:
        raise DuplicateError(f"section {title!r} already exists")
    if level < 2 or level > 6:
        raise ValueError("section level must be between 2 and 6")

    if after:
        anchor = doc.find_section(after)
        if anchor is None:
            raise NotFoundError(f"no section named {after!r}")
        index = doc.sections.index(anchor) + 1
        while index < len(doc.sections) and doc.sections[index].level > anchor.level:
            index += 1
    elif before:
        anchor = doc.find_section(before)
        if anchor is None:
            raise NotFoundError(f"no section named {before!r}")
        index = doc.sections.index(anchor)
    else:
        index = _default_index(doc)

    section = Section(
        level=level,
        title=title,
        raw_heading=f"{'#' * level} {title}",
        blocks=[Text([""])],
    )
    doc.sections.insert(index, section)
    return section


def remove_section(doc: Document, name: str, force: bool = False) -> Section:
    """Remove a section and its subsections."""
    section = doc.find_section(name)
    if section is None:
        raise NotFoundError(f"no section named {name!r}")
    index = doc.sections.index(section)
    end = index + 1
    while end < len(doc.sections) and doc.sections[end].level > section.level:
        end += 1
    doomed = doc.sections[index:end]
    count = sum(len(s.entries()) for s in doomed)
    if count and not force:
        raise OpossumError(
            f"section {section.title!r} still holds {count} "
            f"{'entry' if count == 1 else 'entries'}; pass --force to remove it anyway"
        )
    del doc.sections[index:end]
    return section


def rename_section(doc: Document, old: str, new: str) -> Section:
    """Rename a section, keeping the rest of its heading line intact."""
    section = doc.find_section(old)
    if section is None:
        raise NotFoundError(f"no section named {old!r}")
    if doc.find_section(new) is not None:
        raise DuplicateError(f"section {new!r} already exists")
    section.title = new.strip()
    section.raw_heading = f"{'#' * section.level} {section.title}"
    return section


# -- whole-document operations -------------------------------------------


def sort_entries(doc: Document, section_name: str | None = None) -> int:
    """Sort entry lists alphabetically.  Returns the number of lists changed."""
    if section_name:
        target = doc.find_section(section_name)
        if target is None:
            raise NotFoundError(f"no section named {section_name!r}")
        sections = [target]
    else:
        sections = doc.content_sections()

    changed = 0
    for section in sections:
        for entry_list in section.entry_lists():
            before = list(entry_list.entries)
            entry_list.entries = _sorted_entries(entry_list.entries)
            if entry_list.entries != before:
                changed += 1
    return changed


def _sorted_entries(entries: list[Entry]) -> list[Entry]:
    """Sort top-level entries, keeping nested children with their parent."""
    groups: list[tuple[Entry, list[Entry]]] = []
    orphans: list[Entry] = []
    for entry in entries:
        if entry.depth == 0:
            groups.append((entry, []))
        elif groups:
            groups[-1][1].append(entry)
        else:
            orphans.append(entry)
    groups.sort(key=lambda group: group[0].sort_key())
    result = list(orphans)
    for parent, children in groups:
        result.append(parent)
        result.extend(children)
    return result


def normalize(doc: Document, sort: bool = False) -> None:
    """Apply formatting fixes that never change meaning."""
    for section in doc.sections:
        section.raw_heading = section.raw_heading.rstrip()
        for block in section.blocks:
            if isinstance(block, Text):
                block.lines = _normalize_text(block.lines)
            else:
                for entry in block.entries:
                    entry.bullet = "-"
                    entry.gap = " "
                    entry.indent = "  " * entry.depth
                    entry.description = entry.description.rstrip()
                    if entry.description:
                        entry.separator = DEFAULT_SEPARATOR
                    entry.raw_tail = entry.raw_tail.rstrip()
    doc.preamble = [line.rstrip() for line in doc.preamble]
    prune_empty_lists(doc)
    if sort:
        sort_entries(doc)
    normalize_trailing(doc)


def _normalize_text(lines: list[str]) -> list[str]:
    """Trim trailing whitespace and collapse blank runs, leaving code alone."""
    result: list[str] = []
    blanks = 0
    in_fence = False
    for line in lines:
        if FENCE_RE.match(line):
            in_fence = not in_fence
            blanks = 0
            result.append(line.rstrip())
            continue
        if in_fence:
            result.append(line)
            continue
        line = line.rstrip()
        if line:
            blanks = 0
            result.append(line)
            continue
        blanks += 1
        if blanks < 2:
            result.append(line)
    return result


def normalize_trailing(doc: Document) -> None:
    """Make the document end with exactly one newline and no blank lines."""
    for section in reversed(doc.sections):
        _strip_trailing_blanks(section.blocks)
        if section.blocks or section.raw_heading:
            break
    doc.trailing_newline = True


def section_tree(doc: Document) -> list[tuple[Section, int]]:
    """Content sections with their entry counts, in document order."""
    return [(s, len(s.entries())) for s in doc.content_sections()]


def section_slug(section: Section) -> str:
    return slugify(section.title)
