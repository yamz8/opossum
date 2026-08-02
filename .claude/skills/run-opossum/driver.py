#!/usr/bin/env python3
"""Drive the opossum CLI end to end and report what actually happened.

opossum has no UI to screenshot: it is a CLI whose observable behaviour is
(a) the exit code, (b) what it prints, and (c) how it rewrites a markdown file
in place. This driver exercises all three against a throwaway list, so an agent
can change the code and immediately see whether the real command still works.

    python3 .claude/skills/run-opossum/driver.py            # CLI lifecycle
    python3 .claude/skills/run-opossum/driver.py --keep     # keep the list to poke
    python3 .claude/skills/run-opossum/driver.py --library  # internals, no CLI
    python3 .claude/skills/run-opossum/driver.py --network  # + the link checker
    python3 .claude/skills/run-opossum/driver.py --bin ./venv/bin/opossum

Exit code is 0 when every step behaved, 1 otherwise.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

# Hosts an isolated container can usually still reach. github.com and
# example.com are commonly blocked by egress policy, which makes them useless
# as a positive test of the link checker.
REACHABLE = "https://pypi.org/project/pip/"
MISSING = "https://pypi.org/nonexistent-path-xyz"


class Driver:
    def __init__(self, binary: list[str], workdir: Path) -> None:
        self.binary = binary
        self.workdir = workdir
        self.failures: list[str] = []
        self.steps = 0

    # -- running ---------------------------------------------------------

    def run(self, *args: str, expect: int = 0, timeout: int = 120):
        """Run one opossum command and check its exit code."""
        self.steps += 1
        process = subprocess.run(
            [*self.binary, *args],
            cwd=self.workdir,
            capture_output=True,
            text=True,
            timeout=timeout,
            env={
                "PATH": "/usr/bin:/bin:/usr/local/bin",
                "NO_COLOR": "1",
                "HOME": str(self.workdir),
                # Needed by the `python -m opossum` fallback, which runs from
                # the scratch directory and would not otherwise find the package.
                "PYTHONPATH": str(ROOT),
            },
        )
        shown = " ".join(args)[:60]
        if process.returncode != expect:
            detail = (process.stderr or process.stdout).strip().splitlines()
            self.failures.append(
                f"`opossum {shown}` exited {process.returncode}, expected {expect}"
                + (f" — {detail[-1]}" if detail else "")
            )
        return process

    def expect_in_readme(self, needle: str, present: bool = True) -> None:
        self.steps += 1
        readme = self.workdir / "README.md"
        if not readme.is_file():
            self.failures.append("no README.md was written — did `opossum init` run?")
            raise SystemExit(self.report())
        body = readme.read_text(encoding="utf-8")
        if (needle in body) != present:
            self.failures.append(
                f"README {'should contain' if present else 'should not contain'}: {needle!r}"
            )

    def expect_output(self, process, needle: str) -> None:
        self.steps += 1
        if needle not in (process.stdout + process.stderr):
            self.failures.append(f"expected {needle!r} in the output of the last command")

    # -- flows -----------------------------------------------------------

    def lifecycle(self) -> None:
        """Everything a person does to a list, in the order they do it."""
        out = self.run("init", "Awesome Possums", "--description", "Everything about possums.")
        self.expect_output(out, "Created Awesome Possums")
        self.expect_in_readme("# Awesome Possums")

        # The scaffold ships one placeholder entry; replace it.
        self.run("rm", "https://example.com")
        self.expect_in_readme("example.com", present=False)

        # Sections, then entries into them.
        self.run("section", "add", "Tools", "--after", "Getting Started")
        self.run("add", "Zulu", "https://zulu.example", "-s", "Tools", "-d", "The last one.")
        self.run("add", "Alpha", "https://alpha.example", "-s", "Tools", "-d", "The first one.")

        # Alphabetical insertion into an already-sorted section.
        body = (self.workdir / "README.md").read_text(encoding="utf-8")
        self.steps += 1
        if body.index("Alpha]") > body.index("Zulu]"):
            self.failures.append("a new entry was not inserted in alphabetical position")

        # The table of contents tracks the new section without being asked.
        self.expect_in_readme("- [Tools](#tools)")

        # Refusals: duplicate URL and unknown entry both exit 2.
        duplicate = self.run("add", "Copy", "https://alpha.example", "-s", "Tools", expect=2)
        self.expect_output(duplicate, "already listed")
        missing = self.run("rm", "https://nope.example", expect=2)
        self.expect_output(missing, "no entry matching")

        # A dry run prints a diff and leaves the file alone.
        before = (self.workdir / "README.md").read_text(encoding="utf-8")
        preview = self.run("add", "Bravo", "https://bravo.example", "-s", "Tools", "-d", "Two.", "-n")
        self.expect_output(preview, "+- [Bravo](https://bravo.example) - Two.")
        self.steps += 1
        if (self.workdir / "README.md").read_text(encoding="utf-8") != before:
            self.failures.append("--dry-run wrote to the file")

        # The CI-shaped checks: all three must be clean on a freshly built list.
        self.run("fmt", "--check")
        self.run("toc", "--check")
        self.run("lint", "--strict")

        # And they must fail loudly once the file is damaged by hand.
        readme = self.workdir / "README.md"
        readme.write_text(
            readme.read_text(encoding="utf-8").replace("- [Tools](#tools)", "- [Gone](#gone)"),
            encoding="utf-8",
        )
        broken = self.run("lint", expect=1)
        self.expect_output(broken, "dead-anchor")
        self.run("toc", "--check", expect=1)
        self.run("toc")
        self.run("lint", "--strict")

        # Read-only reporting.
        listing = self.run("ls", "--json")
        self.expect_output(listing, '"section": "Tools"')
        stats = self.run("stats")
        self.expect_output(stats, "entries:")

    def network(self) -> None:
        """Prove the link checker really distinguishes alive from dead."""
        readme = self.workdir / "README.md"
        readme.write_text(
            readme.read_text(encoding="utf-8")
            + f"\n## Links\n\n- [Alive]({REACHABLE}) - Should answer 200.\n"
            f"- [Dead]({MISSING}) - Should answer 404.\n",
            encoding="utf-8",
        )
        self.run("toc")
        result = self.run("check", "--section", "Links", "--timeout", "20", expect=1, timeout=180)
        self.expect_output(result, "200")
        self.expect_output(result, "404")
        self.expect_output(result, "1/2 links ok")

    def library(self) -> None:
        """The path most changes actually touch: the model, without the CLI."""
        self.steps += 1
        script = """
import sys
from opossum.parser import parse
from opossum.invariants import check
from opossum import edit
from opossum.toc import update_toc

text = open("README.md", encoding="utf-8").read()

doc = parse(text)
assert doc.render() == text, "round-trip is broken"
assert doc.title.startswith("Awesome"), doc.title

names = [entry.name for _, entry in doc.entries()]
assert names, "no entries parsed"

edit.add_entry(doc, "Tools", "Probe", "https://probe.example", "Added from Python.")
assert "- [Probe](https://probe.example) - Added from Python." in doc.render()
update_toc(doc)

violations = check(text)
assert not violations, violations

print("library ok:", len(names), "entries,", len(doc.content_sections()), "sections")
"""
        process = subprocess.run(
            [sys.executable, "-c", script],
            cwd=self.workdir,
            capture_output=True,
            text=True,
            env={"PATH": "/usr/bin:/bin", "PYTHONPATH": str(ROOT)},
        )
        if process.returncode != 0:
            last = (process.stderr or process.stdout).strip().splitlines()
            self.failures.append("library check failed: " + (last[-1] if last else "?"))
        else:
            print(process.stdout.strip())

    # -- reporting -------------------------------------------------------

    def report(self) -> int:
        print()
        if self.failures:
            print(f"FAILED — {len(self.failures)} of {self.steps} checks:")
            for failure in self.failures:
                print(f"  {failure}")
            return 1
        print(f"ok — {self.steps} checks passed")
        return 0


def resolve_binary(explicit: str | None) -> list[str]:
    """Prefer an installed `opossum`, fall back to the source tree.

    Paths are made absolute: every command runs with the scratch list as its
    working directory, so a relative `--bin .venv/bin/opossum` would not
    resolve there.
    """
    if explicit:
        candidate = Path(explicit)
        return [str(candidate.resolve() if candidate.exists() else candidate)]
    found = shutil.which("opossum")
    if found:
        return [found]
    return [sys.executable, "-m", "opossum"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--bin", help="opossum executable to drive")
    parser.add_argument("--keep", action="store_true", help="keep the scratch list")
    parser.add_argument("--library", action="store_true", help="also exercise the model directly")
    parser.add_argument("--network", action="store_true", help="also exercise the link checker")
    args = parser.parse_args(argv)

    binary = resolve_binary(args.bin)
    workdir = Path(tempfile.mkdtemp(prefix="opossum-drive-"))
    print(f"driving: {' '.join(binary)}")
    print(f"list:    {workdir}/README.md\n")

    driver = Driver(binary, workdir)
    try:
        driver.lifecycle()
        if args.network:
            driver.network()
        if args.library:
            driver.library()
    finally:
        if args.keep:
            print(f"\nkept: {workdir}")
        else:
            shutil.rmtree(workdir, ignore_errors=True)

    return driver.report()


if __name__ == "__main__":
    sys.exit(main())
