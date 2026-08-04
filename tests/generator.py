"""A seeded generator of awkward-but-plausible awesome lists.

Used to feed :mod:`opossum.invariants` inputs nobody thought to write a test
for.  Every document is a pure function of its seed, so a failure reported by
the fuzzer is reproducible with ``document(seed)``.
"""

from __future__ import annotations

import random

NAMES = [
    "Alpha", "bravo", "Charlie Two", "délta", "Echo!", "Foxtrot & Sons",
    "golf", "Hotel (Old)", "india", "Juliet's", "kilo", "C++ Lima",
    "日本語", "Mike 🦝", "November", "oscar", "Papa-Quebec", "{fmt}",
]
HOSTS = ["alpha.example", "bravo.example", "charlie.example", "delta.example"]
DESCRIPTIONS = [
    "Does a thing.",
    "lowercase and unpunctuated",
    "Has a - dash inside it.",
    "Ends with an exclamation!",
    "Mentions [a link](https://inline.example) inline.",
    "Unicode: café, 日本語, 🦝.",
    "",
]
SECTIONS = [
    "Tools", "Books", "Videos", "Command Line", "C++ & Friends", "Café",
    "Testing", "Miscellaneous", "日本語", "Editors",
]
PROSE = [
    "Some prose about the section.",
    "",
    "**Bold statement.**",
    "> A quoted aside.",
    "| a | b |",
    "| - | - |",
    "<!-- an html comment -->",
]
FENCES = [
    "```sh\nopossum add 'X' https://x.example\n```",
    "```md\n- [Looks Like An Entry](https://nope.example) - But is not.\n```",
    "~~~\n- [Neither](https://nope2.example)\n~~~",
]
SEPARATORS = [" - ", " — ", ": ", " -  "]
BULLETS = ["-", "*", "+"]


def _entry(rng: random.Random, depth: int = 0) -> str:
    name = rng.choice(NAMES)
    url = f"https://{rng.choice(HOSTS)}/{rng.randrange(1000)}"
    if rng.random() < 0.1:
        url += "_(disambiguation)"
    line = f"{'  ' * depth}{rng.choice(BULLETS)} [{name}]({url})"
    roll = rng.random()
    if roll < 0.1:
        return line
    if roll < 0.2:
        return f"{line} ![badge](https://img.example/b.svg) trailing text"
    description = rng.choice(DESCRIPTIONS)
    if not description:
        return line
    trailing = "  " if rng.random() < 0.1 else ""
    return f"{line}{rng.choice(SEPARATORS)}{description}{trailing}"


def _section(rng: random.Random, title: str, level: int) -> list[str]:
    lines = [f"{'#' * level} {title}", ""]
    for _ in range(rng.randrange(0, 2)):
        lines.append(rng.choice(PROSE))
    if lines[-1]:
        lines.append("")
    if rng.random() < 0.15:
        lines.extend(rng.choice(FENCES).split("\n"))
        lines.append("")
    depth = 0
    for _ in range(rng.randrange(0, 6)):
        if rng.random() < 0.2:
            depth = min(depth + 1, 2)
        elif rng.random() < 0.3:
            depth = 0
        lines.append(_entry(rng, depth))
    if rng.random() < 0.2 and lines[-1]:
        # A second list in the same section, split by prose.
        lines.extend(["", rng.choice(PROSE) or "More entries:", ""])
        for _ in range(rng.randrange(1, 3)):
            lines.append(_entry(rng))
    lines.append("")
    return lines


def document(seed: int) -> str:
    """Build a complete list document from ``seed``."""
    rng = random.Random(seed)
    lines: list[str] = []

    if rng.random() < 0.15:
        lines.extend(['<div align="center">', "\t<img src=logo.svg>", "</div>", ""])

    badge = " [![Awesome](https://awesome.re/badge.svg)](https://awesome.re)"
    title = f"# Awesome {rng.choice(SECTIONS)}"
    lines.append(title + (badge if rng.random() < 0.7 else ""))
    lines.append("")
    if rng.random() < 0.85:
        lines.extend([f"> {rng.choice(DESCRIPTIONS) or 'A curated list.'}", ""])

    titles = rng.sample(SECTIONS, rng.randrange(1, 6))
    if rng.random() < 0.8:
        lines.extend(["## Contents", ""])
        for title in titles:
            if rng.random() < 0.85:  # a deliberately incomplete ToC sometimes
                anchor = title.lower().replace(" ", "-").replace("&", "").replace("+", "")
                lines.append(f"- [{title}](#{anchor})")
        lines.append("")

    for title in titles:
        lines.extend(_section(rng, title, 2))
        for _ in range(rng.randrange(0, 3)):
            lines.extend(_section(rng, f"{title} {rng.choice(['Tools', 'Extras'])}", 3))

    if rng.random() < 0.7:
        lines.extend(["## Contributing", "", "Send a pull request.", ""])

    text = "\n".join(lines)
    while text.endswith("\n\n"):
        text = text[:-1]
    if rng.random() < 0.05:
        text = text.rstrip("\n")
    return text
