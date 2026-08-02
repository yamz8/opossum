# opossum

A zero-dependency Python CLI for creating and maintaining GitHub style awesome
lists. `opossum/` is the package, `tests/` the suite, `plugin/` a Claude Code
plugin that teaches Claude to use the CLI in other repositories.

## How to check your work

```sh
python tools/check.py              # tests + corpus + fuzz + end-to-end CLI (~5s)
python tools/check.py --fuzz 20000 # longer fuzz sweep before a release
python tools/check.py --network    # also verify against four real awesome lists
python tools/check.py --file X.md  # verify the invariants against one list
```

`tools/check.py` is the gate. Run it before saying a change works — the unit
tests alone do not cover the invariants, and the invariants are where the real
bugs have been.

The plain suite (`python -m unittest discover`) runs in about a second and is
what the edit hook runs automatically.

## The invariants

`opossum/invariants.py` holds the properties every operation must preserve.
They apply to *any* input, not just the fixtures:

1. **Round-trip**: `parse(text).render() == text`, byte for byte. Anything the
   model does not understand is preserved verbatim.
2. **fmt is idempotent** and produces markdown that itself round-trips.
3. **fmt and sort preserve the entry set** — no entry is lost or invented.
4. **Rebuilding the ToC twice changes nothing the second time**, and a rebuilt
   ToC never points at a heading that does not exist.
5. **add then remove restores the document** exactly, as the CLI performs them.
6. **Lint never raises** and never reports a line outside the file.

They run against `tests/corpus/*.md` (fixtures of shapes real lists use) and
against generated documents from `tests/generator.py`. Generation is seeded, so
a fuzz failure is reproducible:

```sh
python -c "from tests.generator import document; print(document(885))"
```

Both bugs found after the first release came from this harness, not from the
unit tests: a lost bullet gap (`*   [X]` re-rendered as `* [X]`) and blank-line
drift when adding to a section with no entry list. **When you touch the parser,
renderer, or `edit.py`, widen the corpus or the generator rather than only
adding a unit test.**

## Architecture

| Module | Holds |
| --- | --- |
| `model.py` | `Document` / `Section` / `EntryList` / `Entry`, and rendering |
| `parser.py` | markdown to `Document`; anything unmodeled becomes verbatim `Text` |
| `slug.py` | GitHub-compatible heading anchors, with duplicate suffixing |
| `edit.py` | entry and section edits, sorting, formatting |
| `toc.py` | table of contents generation |
| `lint.py` | convention rules, each returning `Issue`s |
| `links.py` | threaded link checking |
| `github.py` | repository metadata for `--fetch` and `enrich` |
| `scaffold.py` | `init` templates |
| `cli.py` | argparse commands, one `cmd_*` per subcommand |
| `invariants.py` | the properties above, importable so failures reproduce |

The parser is deliberately partial. It understands headings and link list items;
everything else lands in a `Text` block and is re-rendered unchanged. That is
what makes the round-trip invariant hold, so **do not "improve" the parser by
making it interpret more markdown** unless the round-trip test still passes.

## Conventions

- **No runtime dependencies.** Standard library only, Python 3.9+. Annotations
  are deferred (`from __future__ import annotations`) so `X | None` is fine.
- Tests use `unittest`, not pytest (though pytest runs them).
- Errors users can cause raise `OpossumError` subclasses; `cli.main` turns them
  into `error: ...` on stderr with exit code 2.
- Lint severity has a rule: **errors are things that break a list** (missing
  title or description, dead anchor, same link twice in one section);
  everything else is a warning. Real lists carry warnings, and `opossum lint`
  must stay usable on `sindresorhus/awesome` — verify with
  `python tools/check.py --network` before tightening a rule.

## Working on a change

1. Make the change.
2. `python tools/check.py` — the edit hook runs the fast suite for you, but the
   gate is what catches invariant regressions.
3. If you changed parsing, rendering or editing, run `--fuzz 20000` and
   `--network` too.
4. Update `README.md` when you add or change a command, and `CLAUDE.md` when you
   change an invariant or a convention.
