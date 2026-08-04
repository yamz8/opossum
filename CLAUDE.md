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

**`tools/check.py` is the gate — the unit tests alone do not cover the
invariants, and the invariants are where the real bugs have been.** A Stop hook
runs it automatically while there is uncommitted work under `opossum/`,
`tests/` or `tools/`; an edit hook runs the fast suite after each Python edit.

## The invariants

`opossum/invariants.py` holds the properties every operation must preserve, for
*any* input rather than just the fixtures:

1. **Round-trip**: `parse(text).render() == text`, byte for byte.
2. **fmt is idempotent** and produces markdown that itself round-trips.
3. **fmt and sort preserve the entry set** — no entry lost or invented.
4. **Rebuilding the ToC twice changes nothing the second time**, and never
   points at a heading that does not exist.
5. **add then remove restores the document** exactly, as the CLI performs them.
6. **Lint never raises** and never reports a line outside the file.

They run against `tests/corpus/*.md` and generated documents from
`tests/generator.py`. Generation is seeded, so a failure is reproducible:

```sh
python -c "from tests.generator import document; print(document(885))"
```

Both bugs found after the first release came from this harness, not the unit
tests: a lost bullet gap (`*   [X]` re-rendered as `* [X]`) and blank-line drift
when adding to a section with no entry list. **When you touch the parser,
renderer or `edit.py`, widen the corpus or the generator rather than only
adding a unit test.**

## Non-obvious design

- **The parser is deliberately partial.** It understands headings and link list
  items; everything else becomes a verbatim `Text` block. That is what makes the
  round-trip invariant hold, so **do not "improve" it to interpret more
  markdown** unless the round-trip test still passes.
- `invariants.py` is importable on purpose, so a failure reproduces from a shell
  against any real list rather than only inside the suite.
- Lint severity has a rule: **errors are things that break a list** (missing
  title or description, dead anchor, same link twice in one section);
  everything else is a warning. Real lists carry warnings, and `opossum lint`
  must stay usable on `sindresorhus/awesome` — check with
  `python tools/check.py --network` before tightening a rule.

## Conventions

- **No runtime dependencies.** Standard library only, Python 3.9+. Annotations
  are deferred (`from __future__ import annotations`) so `X | None` is fine.
- Tests use `unittest`, not pytest (though pytest runs them).
- Errors users can cause raise `OpossumError` subclasses; `cli.main` turns them
  into `error: ...` on stderr with exit code 2.
- Update `README.md` when you add or change a command — a test enforces that
  every subcommand appears in both the README and the plugin skill.
- The version lives in three files (`opossum/__init__.py`, `pyproject.toml`,
  `plugin/.claude-plugin/plugin.json`) and must match the newest `CHANGELOG.md`
  entry; tests enforce all four. Releases are tag-driven — see `RELEASING.md`.
