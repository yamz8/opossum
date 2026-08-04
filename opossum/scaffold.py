"""Templates for ``opossum init``."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from .errors import OpossumError

BADGE = "[![Awesome](https://awesome.re/badge.svg)](https://awesome.re)"

README = """\
# {title} {badge}

> {description}

## Contents

- [{section}](#{section_slug})
- [Contributing](#contributing)

## {section}

- [Example](https://example.com) - Replace this with the first awesome thing.

## Contributing

Contributions are welcome! Please read the [contribution guidelines]\
(contributing.md) first.
"""

CONTRIBUTING = """\
# Contribution Guidelines

Thanks for taking the time to contribute!

Please make sure your suggestion belongs on this list before opening a pull
request.

## Adding something to the list

- Make an individual pull request for each suggestion.
- Use the format `- [Name](link) - Description.`
- Keep descriptions short, start them with a capital letter and end them with a
  period.
- Add your entry to the end of the relevant category; entries are kept
  alphabetically sorted.
- Check your spelling and grammar.
- New categories, or improvements to the existing ones, are welcome.
- Make sure your text editor is set to strip trailing whitespace.

If you have `opossum` installed you can do all of the above with:

```sh
opossum add "Name" https://example.com --section "{section}" --description "What it does."
opossum fmt
opossum lint
```

## Removing something from the list

Open a pull request or issue explaining why the entry no longer belongs here,
for example because the project is unmaintained or the link is dead.
"""

CODE_OF_CONDUCT = """\
# Code of Conduct

## Our Pledge

We as members, contributors, and maintainers pledge to make participation in
this project a harassment-free experience for everyone.

## Our Standards

Examples of behaviour that contributes to a positive environment:

- Being respectful of differing opinions and experiences.
- Giving and gracefully accepting constructive feedback.
- Focusing on what is best for the community.

Examples of unacceptable behaviour:

- Trolling, insulting or derogatory comments, and personal attacks.
- Public or private harassment.
- Publishing others' private information without explicit permission.

## Enforcement

Maintainers are responsible for clarifying and enforcing these standards and
may remove, edit, or reject contributions that do not align with this Code of
Conduct.

Instances of abusive or otherwise unacceptable behaviour may be reported to the
maintainers of this repository. All complaints will be reviewed and
investigated promptly and fairly.
"""

CC0 = """\
# CC0 1.0 Universal

The person who associated a work with this deed has dedicated the work to the
public domain by waiving all rights to the work worldwide under copyright law,
including all related and neighbouring rights, to the extent allowed by law.

You can copy, modify, distribute and perform the work, even for commercial
purposes, all without asking permission.

The full legal text is available at:
https://creativecommons.org/publicdomain/zero/1.0/legalcode
"""

MIT = """\
MIT License

Copyright (c) {year} {author}

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""

WORKFLOW = """\
name: lint

on:
  push:
    branches: [main]
  pull_request:

jobs:
  awesome-lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-python@v7
        with:
          python-version: '3.11'
      - run: pip install opossum-awesome
      - run: opossum lint README.md
"""


def normalize_title(title: str) -> str:
    title = " ".join(title.split())
    if not title:
        raise OpossumError("the list needs a title")
    if not title.lower().startswith("awesome"):
        title = f"Awesome {title}"
    return title


def init(
    directory: Path,
    title: str,
    description: str = "",
    section: str = "Getting Started",
    license: str = "cc0",
    author: str = "",
    workflow: bool = True,
    force: bool = False,
) -> list[Path]:
    """Write a new awesome list skeleton, returning the files created."""
    from .slug import slugify

    directory = Path(directory)
    title = normalize_title(title)
    subject = title[len("Awesome ") :] if title.lower().startswith("awesome ") else title
    description = description.strip() or f"A curated list of awesome {subject} resources."
    if not description.endswith((".", "!", "?")):
        description += "."

    files = {
        "README.md": README.format(
            title=title,
            badge=BADGE,
            description=description,
            section=section,
            section_slug=slugify(section),
        ),
        "contributing.md": CONTRIBUTING.format(section=section),
        "code-of-conduct.md": CODE_OF_CONDUCT,
    }
    license = license.lower()
    if license == "cc0":
        files["license"] = CC0
    elif license == "mit":
        files["license"] = MIT.format(year=date.today().year, author=author or "the authors")
    elif license not in ("none", ""):
        raise OpossumError(f"unknown license {license!r}, expected cc0, mit or none")
    if workflow:
        files[".github/workflows/lint.yml"] = WORKFLOW

    existing = [name for name in files if (directory / name).exists()]
    if existing and not force:
        raise OpossumError(
            "refusing to overwrite " + ", ".join(sorted(existing)) + "; pass --force"
        )

    written = []
    for name, content in files.items():
        path = directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        written.append(path)
    return written
