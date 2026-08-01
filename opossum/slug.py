"""GitHub-compatible heading anchor generation."""

from __future__ import annotations

import re

_IMAGE_RE = re.compile(r"!\[([^\]]*)\]\([^)]*\)")
_LINK_RE = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_INLINE_MARKS_RE = re.compile(r"[`*_~]")
_STRIP_RE = re.compile(r"[^\w\- ]", re.UNICODE)


def heading_text(title: str) -> str:
    """Plain text of a heading, with markdown formatting removed.

    Images contribute no text to a rendered heading, so badges drop out.
    """
    text = _IMAGE_RE.sub("", title)
    text = _LINK_RE.sub(r"\1", text)
    text = _INLINE_MARKS_RE.sub("", text)
    return " ".join(text.split())


def slugify(title: str) -> str:
    """Anchor GitHub would generate for ``title`` (ignoring duplicates)."""
    text = heading_text(title).lower()
    text = _STRIP_RE.sub("", text)
    return text.strip().replace(" ", "-")


class Slugger:
    """Slug generator that disambiguates repeats the way GitHub does."""

    def __init__(self) -> None:
        self._seen: dict[str, int] = {}

    def slug(self, title: str) -> str:
        base = slugify(title)
        count = self._seen.get(base, 0)
        self._seen[base] = count + 1
        return base if count == 0 else f"{base}-{count}"
