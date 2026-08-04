---
name: awesome-list
description: Edit and maintain a GitHub style awesome list (a README with "# Awesome X", a "> description" and a "## Contents" table of contents) using the opossum CLI instead of hand-editing markdown. Use when adding, removing or reordering entries or sections, when the table of contents needs updating, when checking a list for dead links or convention violations, when reviewing a pull request that adds entries, or when starting a new awesome list. Triggers on "awesome list", "add this to the list", "curate", "awesome-lint", "table of contents", "opossum".
---

# Maintaining an awesome list

Awesome lists are structured data wearing a markdown costume: sections of
`- [Name](url) - Description.` entries, mirrored by a table of contents. Editing
that structure by hand is how lists drift — stale ToCs, duplicate links,
inconsistent descriptions, broken anchors.

`opossum` edits the structure directly. **Prefer it over Edit/Write on the
list's README.**

## Setup

Check first, install only if missing:

```sh
opossum --version || pip install opossum-awesome
```

Every command finds the nearest `README.md` by walking up from the working
directory. Pass `--path` for a list somewhere else.

## The rules

1. **Do not hand-edit the list's markdown.** Entries, sections and the ToC all
   have commands. Hand edits are what the tool exists to prevent.
2. **Run `opossum lint` before you call the job done.** Fix errors; mention
   remaining warnings rather than silently leaving them.
3. **Preview with `-n/--dry-run`** when the change is large or you are unsure
   which section it lands in — it prints a diff instead of writing.
4. **Let opossum place the entry.** It inserts alphabetically when the section
   is already sorted and appends otherwise. Do not reorder by hand.
5. **The ToC updates itself** on every edit. Never edit it manually; run
   `opossum toc` if it looks stale.

## Adding an entry

```sh
opossum add "Name" https://example.com --section "Tools" --description "What it does."
```

- Descriptions start with a capital letter and end with `.`, `!` or `?` — this
  is a convention the linter enforces. Keep them to one short line saying what
  the thing *is*, not how great it is.
- For a GitHub repo, let opossum fill in the name and description:
  `opossum add https://github.com/owner/repo --fetch` (set `GITHUB_TOKEN` to
  avoid rate limits).
- Unsure which section? `opossum section list` shows the sections with entry
  counts.
- A new section needs `--create-section`, or add it explicitly first:
  `opossum section add "Videos" --after "Tools"`.
- Duplicate URLs are rejected. If the entry genuinely belongs in two sections,
  `--allow-duplicate` is the deliberate override, and lint will warn about it.

## Removing and reorganizing

```sh
opossum rm https://example.com          # by URL
opossum rm "Exact Name"                 # or by name
opossum section rename "Tools" "Utilities"
opossum section rm "Videos" --force     # --force required if it still has entries
```

Nested child entries move and delete with their parent.

## Checking a list

```sh
opossum lint                 # conventions; exits 1 on errors
opossum lint --strict        # warnings count as failures too
opossum fmt                  # normalize bullets, separators, whitespace
opossum fmt --sort           # also sort entries alphabetically
opossum check --only-errors  # request every link, report the broken ones
```

`opossum lint` separates errors (things that break the list: missing title or
description, dead anchors, the same link twice in one section) from warnings
(style: unsorted entries, missing punctuation, `http://` URLs). A mature list
usually has warnings; that is expected, not a reason to rewrite it.

`opossum check` hits the network and is slow on a large list — scope it with
`--section` when you only touched one, and raise `--concurrency` when you
really do want the whole list.

## Reviewing a pull request that adds entries

```sh
opossum lint                                   # did the entry follow the conventions?
opossum check --section "<the section touched>" # is the new link alive?
opossum ls --json | python -c "..."            # for any custom check
```

Then say what is actually wrong (formatting, dead link, duplicate, wrong
section) rather than re-describing the diff.

## Starting a new list

```sh
opossum init "Awesome Possums" --description "Everything about possums."
```

Writes `README.md`, `contributing.md`, `code-of-conduct.md`, a license and a
GitHub Actions workflow that lints the list on every push.

## Inspecting without changing

```sh
opossum ls --json        # every entry with its section, URL and description
opossum stats            # counts per section, top domains
opossum section list     # the section tree
```

Use `--json` when you need to compute something over the list; it is stable
output meant for scripting.

## Filling in missing descriptions

`opossum enrich` walks the list, looks up every GitHub entry that has no
description, and writes the repository's own description in the house style.
Run `opossum enrich -n` first to see what it would write — repository
descriptions are sometimes marketing copy rather than a useful one-liner, and
those are worth rewriting by hand.

## Scripting against the model

When a task needs something the CLI does not cover, import the package rather
than parsing markdown yourself — parsing and re-rendering an unmodified list is
byte-identical, so it is safe to load, inspect and write back:

```python
from opossum.parser import parse_file
from opossum.toc import update_toc

doc = parse_file("README.md")
for section, entry in doc.entries():
    ...
update_toc(doc)
open("README.md", "w").write(doc.render())
```
