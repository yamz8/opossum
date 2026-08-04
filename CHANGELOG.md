# Changelog

All notable changes to this project are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[semantic versioning](https://semver.org/spec/v2.0.0.html).

Because opossum rewrites files people have curated for years, "breaking" here
means more than an API change: a release that alters how an untouched list
round-trips, or that promotes a lint warning to an error, is breaking even when
every function signature stays the same.

## [Unreleased]

Nothing yet.

## [0.1.0] - 2026-08-04

First release.

### Added

- `opossum init` — scaffold a list with `README.md`, a contributing guide, a
  code of conduct, a license and a GitHub Actions lint workflow.
- `opossum add` / `opossum rm` — add and remove entries. New entries are
  inserted in alphabetical position when the target section is already sorted
  and appended otherwise; duplicate URLs are rejected unless
  `--allow-duplicate` is passed; nested children move and delete with their
  parent. `--fetch` fills the name and description from the GitHub API.
- `opossum section add|rm|rename|list` — manage sections, with `--after` and
  `--before` for placement.
- `opossum toc` — rebuild the table of contents, following whichever convention
  the list already uses for footer sections rather than imposing one.
- `opossum fmt` — normalize bullets, separators, indentation and whitespace.
  Idempotent, and never touches the inside of code fences.
- `opossum lint` — check a list against the awesome conventions. Errors are
  reserved for things that break a list (missing title or description, dead
  anchor, the same link twice in one section); everything else is a warning,
  promoted to an error by `--strict`.
- `opossum check` — request every link and report the broken ones, `HEAD` with
  a `GET` retry for servers that reject it.
- `opossum ls`, `opossum stats` — read-only reporting, with `--json`.
- `opossum enrich` — backfill missing descriptions from the GitHub API.
- `--dry-run/-n` on every mutating command, printing a unified diff instead of
  writing.
- An importable model (`opossum.parser`, `opossum.model`, `opossum.edit`,
  `opossum.toc`, `opossum.lint`) that the CLI is a thin layer over.
- `opossum.invariants`, the properties every operation must preserve for any
  input, importable so a failure reproduces from a shell against any real list.
- A Claude Code plugin (`/plugin marketplace add yamz8/opossum`) with an
  `awesome-list` skill, `/opossum:awesome-add`, `/opossum:awesome-check`, and a
  hook that lints a list when a matching markdown file is edited.

### Notes

- Parsing and re-rendering an untouched list is byte-identical, verified
  against `sindresorhus/awesome`, `awesome-nodejs`, `awesome-python` and
  `awesome-go`.
- No runtime dependencies. Standard library only, Python 3.9+.

[Unreleased]: https://github.com/yamz8/opossum/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/yamz8/opossum/releases/tag/v0.1.0
