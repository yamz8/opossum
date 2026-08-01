"""Command line interface."""

from __future__ import annotations

import argparse
import difflib
import json
import os
import sys
from pathlib import Path
from urllib.parse import urlparse

from . import __version__, edit, github, lint as lint_mod, links, scaffold
from .errors import OpossumError
from .model import Document
from .parser import parse
from .slug import heading_text
from .toc import update_toc

README_NAMES = ("README.md", "readme.md", "README.markdown", "Readme.md")


# -- helpers -------------------------------------------------------------


def _color(enabled: bool):
    if not enabled:
        return lambda text, _code: text
    return lambda text, code: f"\033[{code}m{text}\033[0m"


def _use_color(stream) -> bool:
    if os.environ.get("NO_COLOR"):
        return False
    return hasattr(stream, "isatty") and stream.isatty()


def find_list(explicit: str | None) -> Path:
    """Locate the list markdown file."""
    if explicit:
        path = Path(explicit)
        if path.is_dir():
            for name in README_NAMES:
                if (path / name).is_file():
                    return path / name
            raise OpossumError(f"no README.md in {path}")
        if not path.is_file():
            raise OpossumError(f"{path} does not exist")
        return path
    for directory in [Path.cwd(), *Path.cwd().parents]:
        for name in README_NAMES:
            candidate = directory / name
            if candidate.is_file():
                return candidate
        if (directory / ".git").exists():
            break
    raise OpossumError("no README.md found, pass one with --path")


def load(args) -> tuple[Path, str, Document]:
    path = find_list(getattr(args, "path", None))
    text = path.read_text(encoding="utf-8")
    return path, text, parse(text, path=str(path))


def save(path: Path, doc: Document, original: str, args, message: str = "") -> int:
    """Write the document back, or show a diff for ``--dry-run``."""
    rendered = doc.render()
    if rendered == original:
        print("no changes")
        return 0
    if getattr(args, "dry_run", False):
        diff = difflib.unified_diff(
            original.splitlines(keepends=True),
            rendered.splitlines(keepends=True),
            fromfile=str(path),
            tofile=f"{path} (new)",
        )
        sys.stdout.writelines(diff)
        return 0
    path.write_text(rendered, encoding="utf-8")
    if message:
        print(message)
    return 0


def _resolve_section(doc: Document, name: str | None) -> str:
    """Pick the section to work on, defaulting when the list has only one."""
    if name:
        return name
    sections = [
        s
        for s in doc.content_sections()
        if s.level == 2 and heading_text(s.title).lower() not in edit.FOOTER_TITLES
    ]
    if len(sections) == 1:
        return sections[0].title
    if not sections:
        raise OpossumError("this list has no sections yet, add one with --create-section")
    raise OpossumError("this list has several sections, pick one with --section")


def _looks_like_url(value: str) -> bool:
    return value.startswith(("http://", "https://"))


# -- commands ------------------------------------------------------------


def cmd_init(args) -> int:
    written = scaffold.init(
        directory=Path(args.dir),
        title=args.title,
        description=args.description or "",
        section=args.section,
        license=args.license,
        author=args.author or "",
        workflow=not args.no_workflow,
        force=args.force,
    )
    root = Path(args.dir)
    print(f"Created {scaffold.normalize_title(args.title)} in {root}:")
    for path in written:
        print(f"  {path.relative_to(root) if root != Path('.') else path}")
    print("\nNext: add your first entry with")
    print(f'  opossum add "Name" https://example.com --section "{args.section}"')
    return 0


def cmd_add(args) -> int:
    path, original, doc = load(args)

    name, url = args.name, args.url
    if url is None:
        if not _looks_like_url(name):
            raise OpossumError("usage: opossum add NAME URL")
        url, name = name, ""

    description = args.description or ""
    if not name or (args.fetch and not description):
        repo = github.parse_repo_url(url)
        if repo is None and not name:
            raise OpossumError(f"cannot derive a name from {url}, pass it explicitly")
        if repo is not None:
            data = github.fetch_repo(*repo) if args.fetch else None
            if not name:
                name = data.name if data else repo[1]
            if args.fetch and not description:
                if data is None:
                    print(f"warning: could not read {repo[0]}/{repo[1]} from GitHub", file=sys.stderr)
                else:
                    description = github.as_sentence(data.description)

    section_name = _resolve_section(doc, args.section)
    sort = None
    if args.sort:
        sort = True
    elif args.no_sort:
        sort = False
    section, entry = edit.add_entry(
        doc,
        section_name,
        name,
        url,
        description=description,
        create_section=args.create_section,
        sort=sort,
        allow_duplicate=args.allow_duplicate,
    )
    if not args.no_toc:
        update_toc(doc, max_level=args.max_level)
    edit.normalize_trailing(doc)
    return save(
        path,
        doc,
        original,
        args,
        f"Added {entry.name} to {heading_text(section.title)}",
    )


def cmd_rm(args) -> int:
    path, original, doc = load(args)
    removed = edit.remove_entry(doc, args.query)
    if not args.no_toc:
        update_toc(doc, max_level=args.max_level)
    edit.normalize_trailing(doc)
    names = ", ".join(entry.name for entry in removed)
    return save(path, doc, original, args, f"Removed {names}")


def cmd_section_add(args) -> int:
    path, original, doc = load(args)
    section = edit.add_section(
        doc, args.title, level=args.level, after=args.after, before=args.before
    )
    if not args.no_toc:
        update_toc(doc, max_level=args.max_level)
    edit.normalize_trailing(doc)
    return save(path, doc, original, args, f"Added section {section.title}")


def cmd_section_rm(args) -> int:
    path, original, doc = load(args)
    section = edit.remove_section(doc, args.title, force=args.force)
    if not args.no_toc:
        update_toc(doc, max_level=args.max_level)
    edit.normalize_trailing(doc)
    return save(path, doc, original, args, f"Removed section {section.title}")


def cmd_section_rename(args) -> int:
    path, original, doc = load(args)
    section = edit.rename_section(doc, args.old, args.new)
    if not args.no_toc:
        update_toc(doc, max_level=args.max_level)
    edit.normalize_trailing(doc)
    return save(path, doc, original, args, f"Renamed section to {section.title}")


def cmd_section_list(args) -> int:
    _, _, doc = load(args)
    tree = edit.section_tree(doc)
    if args.json:
        print(
            json.dumps(
                [
                    {
                        "title": heading_text(section.title),
                        "level": section.level,
                        "anchor": edit.section_slug(section),
                        "entries": count,
                    }
                    for section, count in tree
                ],
                indent=2,
            )
        )
        return 0
    for section, count in tree:
        indent = "  " * (section.level - 2)
        suffix = f" ({count})" if count else ""
        print(f"{indent}{heading_text(section.title)}{suffix}")
    return 0


def cmd_toc(args) -> int:
    path, original, doc = load(args)
    changed = update_toc(doc, max_level=args.max_level)
    if doc.toc_section() is None:
        raise OpossumError("this list has no '## Contents' section")
    if args.check:
        if changed:
            print(f"{path}: the table of contents is out of date", file=sys.stderr)
            return 1
        print("table of contents is up to date")
        return 0
    edit.normalize_trailing(doc)
    return save(path, doc, original, args, "Updated the table of contents")


def cmd_fmt(args) -> int:
    path, original, doc = load(args)
    edit.normalize(doc, sort=args.sort)
    if not args.no_toc:
        update_toc(doc, max_level=args.max_level)
        edit.normalize_trailing(doc)
    if args.check:
        if doc.render() != original:
            print(f"{path}: needs formatting, run 'opossum fmt'", file=sys.stderr)
            return 1
        print("already formatted")
        return 0
    return save(path, doc, original, args, f"Formatted {path}")


def cmd_lint(args) -> int:
    path, original, doc = load(args)
    issues = lint_mod.lint(doc, text=original, root=path.parent)
    if args.json:
        print(
            json.dumps(
                [
                    {
                        "rule": issue.rule,
                        "severity": issue.severity,
                        "message": issue.message,
                        "line": issue.line,
                    }
                    for issue in issues
                ],
                indent=2,
            )
        )
    else:
        paint = _color(_use_color(sys.stdout))
        for issue in issues:
            code = "31" if issue.severity == lint_mod.ERROR else "33"
            location = f"{path}:{issue.line}" if issue.line else str(path)
            print(f"{location}: {paint(issue.severity, code)}: {issue.message} ({issue.rule})")
        errors = sum(1 for issue in issues if issue.severity == lint_mod.ERROR)
        warnings = len(issues) - errors
        if issues:
            print(f"\n{errors} error(s), {warnings} warning(s)")
        else:
            print("no issues found")
    if lint_mod.has_errors(issues):
        return 1
    if args.strict and issues:
        return 1
    return 0


def cmd_ls(args) -> int:
    _, _, doc = load(args)
    rows = []
    for section, entry in doc.entries():
        title = heading_text(section.title)
        if args.section and title.lower() != args.section.strip().lower():
            continue
        rows.append((title, entry))
    if args.json:
        print(
            json.dumps(
                [
                    {
                        "section": title,
                        "name": entry.name,
                        "url": entry.url,
                        "description": entry.description,
                        "line": entry.line,
                    }
                    for title, entry in rows
                ],
                indent=2,
            )
        )
        return 0
    if args.urls:
        for _, entry in rows:
            print(entry.url)
        return 0
    current = None
    for title, entry in rows:
        if title != current:
            if current is not None:
                print()
            print(f"{title}:")
            current = title
        print(f"  {entry.name} - {entry.url}")
    if not rows:
        print("no entries")
    return 0


def cmd_stats(args) -> int:
    _, _, doc = load(args)
    sections = edit.section_tree(doc)
    entries = [entry for _, entry in doc.entries()]
    domains: dict[str, int] = {}
    described = 0
    for entry in entries:
        if entry.description:
            described += 1
        host = urlparse(entry.url).netloc.lower()
        if host.startswith("www."):
            host = host[4:]
        if host:
            domains[host] = domains.get(host, 0) + 1
    top = sorted(domains.items(), key=lambda item: (-item[1], item[0]))[:10]

    if args.json:
        print(
            json.dumps(
                {
                    "title": heading_text(doc.title),
                    "sections": len(sections),
                    "entries": len(entries),
                    "described": described,
                    "domains": dict(top),
                    "per_section": {
                        heading_text(section.title): count for section, count in sections
                    },
                },
                indent=2,
            )
        )
        return 0

    print(heading_text(doc.title) or str(doc.path))
    print(f"  sections: {len(sections)}")
    print(f"  entries:  {len(entries)}")
    if entries:
        print(f"  with a description: {described}/{len(entries)}")
    biggest = sorted(sections, key=lambda item: -item[1])[:5]
    if biggest and biggest[0][1]:
        print("\nlargest sections:")
        for section, count in biggest:
            if count:
                print(f"  {count:>4}  {heading_text(section.title)}")
    if top:
        print("\ntop domains:")
        for host, count in top:
            print(f"  {count:>4}  {host}")
    return 0


def cmd_check(args) -> int:
    _, _, doc = load(args)
    pairs = [
        (heading_text(section.title), entry)
        for section, entry in doc.entries()
        if not args.section or heading_text(section.title).lower() == args.section.lower()
    ]
    results = links.check_entries(pairs, timeout=args.timeout, concurrency=args.concurrency)
    if not results:
        print("no links to check")
        return 0
    paint = _color(_use_color(sys.stdout))
    broken = [result for result in results if not result.ok]
    if args.json:
        print(
            json.dumps(
                [
                    {
                        "section": result.section,
                        "name": result.entry.name,
                        "url": result.entry.url,
                        "status": result.status,
                        "error": result.error,
                        "ok": result.ok,
                    }
                    for result in results
                    if not result.ok or not args.only_errors
                ],
                indent=2,
            )
        )
    else:
        for result in results:
            if result.ok and args.only_errors:
                continue
            code = "32" if result.ok else "31"
            print(f"{paint(result.label, code):>16}  {result.entry.url}  ({result.entry.name})")
        print(f"\n{len(results) - len(broken)}/{len(results)} links ok")
    return 1 if broken else 0


def cmd_enrich(args) -> int:
    path, original, doc = load(args)
    filled = 0
    for _, entry in doc.entries():
        if entry.description or entry.raw_tail:
            continue
        repo = github.parse_repo_url(entry.url)
        if repo is None:
            continue
        data = github.fetch_repo(*repo, timeout=args.timeout)
        if data is None or not data.description:
            continue
        entry.description = github.as_sentence(data.description)
        filled += 1
        print(f"  {entry.name}: {entry.description}")
    if not filled:
        print("nothing to fill in")
        return 0
    edit.normalize_trailing(doc)
    return save(path, doc, original, args, f"Filled in {filled} description(s)")


# -- argument parsing ----------------------------------------------------


def _add_common(parser: argparse.ArgumentParser, *, write: bool = True) -> None:
    parser.add_argument(
        "-p",
        "--path",
        help="path to the list README (defaults to the nearest README.md)",
    )
    if write:
        parser.add_argument(
            "-n",
            "--dry-run",
            action="store_true",
            help="print a diff instead of writing the file",
        )
        parser.add_argument(
            "--no-toc", action="store_true", help="do not refresh the table of contents"
        )
        parser.add_argument(
            "--max-level",
            type=int,
            default=3,
            help="deepest heading level to put in the table of contents (default: 3)",
        )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="opossum",
        description="Create and maintain GitHub style awesome lists.",
    )
    parser.add_argument("--version", action="version", version=f"opossum {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    # init
    init = sub.add_parser("init", help="scaffold a new awesome list")
    init.add_argument("title", help="list title, e.g. \"Awesome Possums\"")
    init.add_argument("-d", "--dir", default=".", help="directory to write to (default: .)")
    init.add_argument("--description", help="one line description for the list")
    init.add_argument(
        "--section", default="Getting Started", help="name of the first section"
    )
    init.add_argument(
        "--license", default="cc0", choices=["cc0", "mit", "none"], help="license to include"
    )
    init.add_argument("--author", help="copyright holder, used by the MIT license")
    init.add_argument(
        "--no-workflow", action="store_true", help="skip the GitHub Actions lint workflow"
    )
    init.add_argument("-f", "--force", action="store_true", help="overwrite existing files")
    init.set_defaults(func=cmd_init)

    # add
    add = sub.add_parser("add", help="add an entry")
    add.add_argument("name", help="entry name, or the URL when it is the only argument")
    add.add_argument("url", nargs="?", help="entry URL")
    add.add_argument("-s", "--section", help="section to add the entry to")
    add.add_argument("-d", "--description", help="entry description")
    add.add_argument(
        "--fetch", action="store_true", help="fill the description from the GitHub API"
    )
    add.add_argument(
        "--create-section", action="store_true", help="create the section if it is missing"
    )
    add.add_argument("--sort", action="store_true", help="always insert alphabetically")
    add.add_argument("--no-sort", action="store_true", help="always append at the end")
    add.add_argument(
        "--allow-duplicate", action="store_true", help="add even if the URL is already listed"
    )
    _add_common(add)
    add.set_defaults(func=cmd_add)

    # rm
    remove = sub.add_parser("rm", aliases=["remove"], help="remove an entry by URL or name")
    remove.add_argument("query", help="URL or exact name of the entry")
    _add_common(remove)
    remove.set_defaults(func=cmd_rm)

    # section
    section = sub.add_parser("section", help="manage sections")
    section_sub = section.add_subparsers(dest="section_command", required=True)

    section_add = section_sub.add_parser("add", help="add a section")
    section_add.add_argument("title")
    section_add.add_argument("--level", type=int, default=2, help="heading level (default: 2)")
    section_add.add_argument("--after", help="insert after this section")
    section_add.add_argument("--before", help="insert before this section")
    _add_common(section_add)
    section_add.set_defaults(func=cmd_section_add)

    section_rm = section_sub.add_parser("rm", aliases=["remove"], help="remove a section")
    section_rm.add_argument("title")
    section_rm.add_argument(
        "-f", "--force", action="store_true", help="remove even if it still has entries"
    )
    _add_common(section_rm)
    section_rm.set_defaults(func=cmd_section_rm)

    section_rename = section_sub.add_parser("rename", help="rename a section")
    section_rename.add_argument("old")
    section_rename.add_argument("new")
    _add_common(section_rename)
    section_rename.set_defaults(func=cmd_section_rename)

    section_list = section_sub.add_parser("list", aliases=["ls"], help="list sections")
    section_list.add_argument("--json", action="store_true", help="output JSON")
    _add_common(section_list, write=False)
    section_list.set_defaults(func=cmd_section_list)

    # toc
    toc = sub.add_parser("toc", help="regenerate the table of contents")
    toc.add_argument(
        "--check", action="store_true", help="exit non-zero when it is out of date"
    )
    _add_common(toc)
    toc.set_defaults(func=cmd_toc)

    # fmt
    fmt = sub.add_parser("fmt", aliases=["format"], help="normalize formatting")
    fmt.add_argument("--sort", action="store_true", help="sort entries alphabetically")
    fmt.add_argument("--check", action="store_true", help="exit non-zero when changes are needed")
    _add_common(fmt)
    fmt.set_defaults(func=cmd_fmt)

    # lint
    lint_parser = sub.add_parser("lint", help="check the list against awesome conventions")
    lint_parser.add_argument("--json", action="store_true", help="output JSON")
    lint_parser.add_argument(
        "--strict", action="store_true", help="treat warnings as failures"
    )
    _add_common(lint_parser, write=False)
    lint_parser.set_defaults(func=cmd_lint)

    # ls
    ls = sub.add_parser("ls", aliases=["list"], help="list entries")
    ls.add_argument("-s", "--section", help="only show this section")
    ls.add_argument("--urls", action="store_true", help="print URLs only")
    ls.add_argument("--json", action="store_true", help="output JSON")
    _add_common(ls, write=False)
    ls.set_defaults(func=cmd_ls)

    # stats
    stats = sub.add_parser("stats", help="show list statistics")
    stats.add_argument("--json", action="store_true", help="output JSON")
    _add_common(stats, write=False)
    stats.set_defaults(func=cmd_stats)

    # check
    check = sub.add_parser("check", help="check every link over the network")
    check.add_argument("-s", "--section", help="only check this section")
    check.add_argument("--timeout", type=float, default=10.0, help="per request timeout")
    check.add_argument("--concurrency", type=int, default=8, help="parallel requests")
    check.add_argument(
        "--only-errors", action="store_true", help="only report broken links"
    )
    check.add_argument("--json", action="store_true", help="output JSON")
    _add_common(check, write=False)
    check.set_defaults(func=cmd_check)

    # enrich
    enrich = sub.add_parser("enrich", help="fill missing descriptions from GitHub")
    enrich.add_argument("--timeout", type=float, default=10.0, help="per request timeout")
    _add_common(enrich)
    enrich.set_defaults(func=cmd_enrich)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except OpossumError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    except BrokenPipeError:  # pragma: no cover - piping into head and friends
        return 0
    except KeyboardInterrupt:  # pragma: no cover
        return 130


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
