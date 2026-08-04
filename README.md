# opossum

Create and maintain GitHub style [awesome lists](https://github.com/sindresorhus/awesome)
from the command line.

`opossum` reads a list's `README.md` as structured data — sections, entries,
links and descriptions — so it can add and remove entries, keep the table of
contents in sync, sort and reformat, lint against the awesome conventions and
check every link, without you hand-editing markdown.

- **Lossless.** Parsing and re-rendering an untouched list is byte-identical,
  including HTML headers, badges, code fences and anything else the parser does
  not model. Verified against `sindresorhus/awesome`, `awesome-nodejs`,
  `awesome-python` and `awesome-go`.
- **No dependencies.** Pure standard library, Python 3.9+.
- **CI friendly.** `lint`, `fmt --check` and `toc --check` exit non-zero when
  something is wrong; `--json` output everywhere for scripting.

## Install

```sh
pip install opossum-awesome
```

Or run it straight from a clone:

```sh
git clone https://github.com/yamz8/opossum
cd opossum
python -m opossum --help
```

## Quick start

```sh
# Scaffold a new list: README.md, contributing.md, code-of-conduct.md,
# a license and a GitHub Actions lint workflow.
opossum init "Awesome Possums" --description "Everything about possums."

# Add entries. The table of contents is refreshed on every edit.
opossum add "Possum Facts" https://possumfacts.example -s "Getting Started" -d "Facts about possums."
opossum section add "Tools" --after "Getting Started"
opossum add "possum-cli" https://github.com/example/possum-cli -s Tools -d "A CLI for possums."

# Keep it tidy and check it.
opossum fmt --sort
opossum lint
opossum check          # every link, over the network
```

Every command finds the nearest `README.md` by walking up from the working
directory; pass `--path` to point somewhere else.

## Commands

| Command | What it does |
| --- | --- |
| `init TITLE` | Scaffold a new list and its supporting files |
| `add NAME URL` | Add an entry, inserted alphabetically when the section is sorted |
| `rm QUERY` | Remove an entry by URL or exact name, with its nested children |
| `section add\|rm\|rename\|list` | Manage sections |
| `toc` | Rebuild the table of contents |
| `fmt` | Normalize bullets, separators, indentation and whitespace |
| `lint` | Check the list against the awesome conventions |
| `ls` | List entries as text, URLs or JSON |
| `stats` | Entry and section counts, top domains |
| `check` | Request every link and report the broken ones |
| `enrich` | Fill missing descriptions from the GitHub API |

Run `opossum <command> --help` for the full set of flags.

### Editing

```sh
opossum add "Name" https://example.com --section Tools --description "What it does."
opossum add https://github.com/owner/repo --fetch          # name and description from GitHub
opossum add "Name" https://example.com --create-section -s "New Section"
opossum rm https://example.com
opossum rm "Name"
```

New entries are inserted in alphabetical position when the target section is
already sorted, and appended otherwise; `--sort` and `--no-sort` override that.
Duplicate URLs are rejected unless you pass `--allow-duplicate`.

Every editing command accepts `--dry-run/-n` to print a unified diff instead of
writing, and `--no-toc` to leave the table of contents alone.

### Formatting

```sh
opossum fmt              # bullets to '-', ' - ' separators, no trailing whitespace
opossum fmt --sort       # also sort entries, keeping nested children with their parent
opossum fmt --check      # exit 1 if the file would change
opossum toc              # rebuild the table of contents
opossum toc --check      # exit 1 if it is out of date
```

`fmt` never touches the inside of code fences, and it is idempotent.

### Linting

```sh
opossum lint             # exit 1 on errors
opossum lint --strict    # exit 1 on warnings too
opossum lint --json
```

Rules cover the title and awesome badge, the `>` description, the table of
contents, heading duplicates within a section, entry format
(`- [Name](url) - Description.`), duplicate links, alphabetical order, dead
anchors, `http://` and tracking URLs, trailing whitespace, and the presence of a
license and contributing guide.

Errors are things that break the list — a missing title or description, a dead
anchor, the same link twice in one section. Everything else is a warning, so a
mature list stays lintable while `--strict` holds a new one to the full
convention.

### Checking links

```sh
opossum check --only-errors --concurrency 16 --timeout 5
opossum check --section Tools --json
```

Links are requested with `HEAD` and retried with `GET` for servers that reject
it. Anchors, `mailto:` and relative links are skipped. Exits 1 if anything is
broken.

### Inspecting a list

```sh
opossum ls                       # entries grouped by section
opossum ls --section Tools --urls
opossum ls --json                # every entry with its section and description
opossum stats                    # counts per section and top domains
opossum stats --json
opossum section list             # the section tree with entry counts
```

### GitHub metadata

`add --fetch` and `enrich` read repository descriptions from the GitHub API.
Set `GITHUB_TOKEN` (or `GH_TOKEN`) to raise the rate limit.

```sh
export GITHUB_TOKEN=ghp_...
opossum enrich           # fill in every missing description
```

## Continuous integration

`opossum init` writes `.github/workflows/lint.yml`, which lints the list on
every push and pull request. To also enforce formatting:

```yaml
- run: pip install opossum-awesome
- run: opossum lint
- run: opossum fmt --check
- run: opossum toc --check
```

## Library use

The CLI is a thin layer over an importable model:

```python
from opossum.parser import parse_file
from opossum.toc import update_toc
from opossum.lint import lint

doc = parse_file("README.md")
print(doc.title, len(list(doc.entries())))

for section, entry in doc.entries():
    if "python" in entry.description.lower():
        print(section.title, entry.name, entry.url)

update_toc(doc)
open("README.md", "w").write(doc.render())

for issue in lint(doc):
    print(issue.format("README.md"))
```

## Using opossum with Claude Code

This repository is also a [Claude Code](https://claude.com/claude-code) plugin.
Installing it teaches Claude to curate a list with the CLI instead of
hand-editing markdown — picking the right section, writing conventional
descriptions, keeping the ToC in sync, and linting before it calls the job done.

```
/plugin marketplace add yamz8/opossum
/plugin install opossum@opossum
```

It adds an `awesome-list` skill that activates whenever you are working on a
list, plus two commands:

- `/opossum:awesome-add <url>` — add an entry, section and description worked out for you
- `/opossum:awesome-check` — lint, format check and link check, reported back

It also installs a hook that lints the list whenever a markdown file that looks
like an awesome list is edited, so a dead anchor or duplicate link is caught the
moment it appears rather than at review time. Only lint *errors* block; warnings
stay quiet.

## Development

```sh
python tools/check.py              # the gate: tests, invariants, fuzzing, CLI run
python tools/check.py --fuzz 20000 # a longer sweep before a release
python tools/check.py --network    # also verify against four real awesome lists
python -m unittest discover        # just the fast suite (or: pytest)
```

`tools/check.py` is what "it works" means here. Beyond the unit tests it
enforces the invariants in `opossum/invariants.py` — round-trip fidelity, `fmt`
idempotency, entry preservation, ToC stability, add/remove symmetry — against a
corpus of awkward fixtures, thousands of generated documents, and optionally the
real `sindresorhus/awesome`, `awesome-nodejs`, `awesome-python` and
`awesome-go`.

Document generation is seeded, so a fuzz failure reproduces exactly:

```sh
python -c "from tests.generator import document; print(document(885))"
```

You can also point the invariants at any list you care about, which is the
fastest way to find out whether opossum will edit it safely:

```sh
python tools/check.py --file path/to/their/README.md
```

Contributors working with Claude Code get `CLAUDE.md`, a `/verify` command, and
two hooks: the fast suite runs after every Python edit, and the gate above must
pass before a turn can end while there is uncommitted work in the code.

Releases are cut by pushing a `vX.Y.Z` tag, which runs the gate, checks the tag
against the package version and publishes to PyPI. See `RELEASING.md` for the
procedure and `CHANGELOG.md` for what has shipped.

## License

MIT
