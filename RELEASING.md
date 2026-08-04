# Releasing

Publishing is driven by the tag: pushing `vX.Y.Z` runs the gate, builds, checks
the tag against the package version, publishes to PyPI and creates a GitHub
release. The only things that are not automated are the two one-time setup
steps below, because they need a PyPI account.

## One-time setup

opossum has never been published, so PyPI has no project to attach a publisher
to yet. That is what a *pending* publisher is for — it claims the name and
authorises the workflow in one step.

1. Sign in to PyPI and open
   [Publishing](https://pypi.org/manage/account/publishing/).
2. Under **Add a new pending publisher**, fill in:

   | Field | Value |
   | --- | --- |
   | PyPI project name | `opossum-awesome` |
   | Owner | `yamz8` |
   | Repository name | `opossum` |
   | Workflow name | `release.yml` |
   | Environment name | `pypi` |

3. In the repository, create the `pypi` [environment](../../settings/environments)
   under Settings → Environments. Adding yourself as a required reviewer means
   a release pauses for approval after the build and before anything is
   published, which is worth the extra click.

No API token is stored anywhere: PyPI verifies the workflow's OIDC identity
directly. If the publisher's fields do not match the workflow exactly — the
environment name in particular — publishing fails with an authentication error
that reads as though the credentials are wrong.

## Cutting a release

1. Update the version in all three places. `tests/test_packaging.py` keeps them
   in agreement with each other and with the changelog, so missing one fails
   the suite rather than the release:
   - `opossum/__init__.py` (`__version__`)
   - `pyproject.toml` (`version`)
   - `plugin/.claude-plugin/plugin.json` (`version`)
2. Move the `## [Unreleased]` entries in `CHANGELOG.md` under a new
   `## [X.Y.Z] - YYYY-MM-DD` heading, and update the link definitions at the
   bottom.
3. Run the gate harder than CI does, since a release is the one thing that
   cannot be taken back:

   ```sh
   python tools/check.py --fuzz 20000
   python tools/check.py --network
   ```

4. Commit, then tag and push:

   ```sh
   git tag -a v0.1.0 -m "opossum 0.1.0"
   git push origin main
   git push origin v0.1.0
   ```

Watch the `release` workflow. It refuses to publish if the tag disagrees with
`__version__`, if the gate fails, or if the built wheel cannot scaffold a list
in a clean virtualenv.

## Versioning

Semantic versioning, with one project-specific reading: opossum edits files
people have curated for years, so a change is **breaking** if it alters how an
untouched list round-trips, or if it promotes a lint warning to an error — even
when no function signature changes. Bump the major version for those.

## If a release goes wrong

PyPI does not allow a version to be reused, even after a deletion. Do not try
to repair a bad release in place: bump the patch version, fix, and publish
again. A release can be yanked (Manage → Releases → Yank) which hides it from
new installs while leaving it available to anything that pinned it.
