#!/usr/bin/env python3
"""Run everything that can tell us opossum is correct.

    python tools/check.py                 # tests, fuzzing, end to end CLI run
    python tools/check.py --fuzz 20000    # a longer fuzz sweep
    python tools/check.py --network       # also verify against real lists
    python tools/check.py --file LIST.md  # verify invariants for one list

Each stage prints ``ok`` or the first failure with enough detail to reproduce
it.  The exit code is non-zero if any stage fails.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from opossum.invariants import check as check_invariants  # noqa: E402
from tests.generator import document  # noqa: E402

REAL_LISTS = {
    "awesome": "https://raw.githubusercontent.com/sindresorhus/awesome/main/readme.md",
    "awesome-nodejs": "https://raw.githubusercontent.com/sindresorhus/awesome-nodejs/main/readme.md",
    "awesome-python": "https://raw.githubusercontent.com/vinta/awesome-python/master/README.md",
    "awesome-go": "https://raw.githubusercontent.com/avelino/awesome-go/main/README.md",
}


class Stage:
    """One named check, timed, with its failures collected."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.failures: list[str] = []
        self.note = ""
        self.seconds = 0.0

    def run(self, function) -> "Stage":
        print(f"{self.name} ... ", end="", flush=True)
        started = time.time()
        try:
            function(self)
        except Exception as error:  # a crashing check is a failing check
            self.failures.append(f"{error.__class__.__name__}: {error}")
        self.seconds = time.time() - started
        status = "ok" if not self.failures else "FAILED"
        print(f"{status} ({self.seconds:.1f}s){f' - {self.note}' if self.note else ''}")
        for failure in self.failures[:10]:
            print(f"    {failure}")
        if len(self.failures) > 10:
            print(f"    ... and {len(self.failures) - 10} more")
        return self


def stage_tests(stage: Stage) -> None:
    loader = unittest.TestLoader()
    suite = loader.discover(str(ROOT / "tests"), top_level_dir=str(ROOT))
    result = unittest.TextTestRunner(verbosity=0, stream=open("/dev/null", "w")).run(suite)
    stage.note = f"{result.testsRun} tests"
    for case, trace in result.failures + result.errors:
        stage.failures.append(f"{case}: {trace.strip().splitlines()[-1]}")


def stage_fuzz(seeds: int):
    def run(stage: Stage) -> None:
        stage.note = f"{seeds} generated documents"
        for seed in range(seeds):
            for violation in check_invariants(document(seed)):
                stage.failures.append(f"seed {seed}: {violation}")
    return run


def stage_corpus(stage: Stage) -> None:
    paths = sorted((ROOT / "tests" / "corpus").glob("*.md"))
    stage.note = f"{len(paths)} fixtures"
    for path in paths:
        for violation in check_invariants(path.read_text(encoding="utf-8")):
            stage.failures.append(f"{path.name}: {violation}")


def stage_cli(stage: Stage) -> None:
    """Drive the real CLI end to end in a scratch directory."""
    workdir = Path(tempfile.mkdtemp(prefix="opossum-check-"))
    try:
        def opossum(*args, expect: int = 0) -> str:
            process = subprocess.run(
                [sys.executable, "-m", "opossum", *args],
                cwd=workdir,
                capture_output=True,
                text=True,
                env={"PYTHONPATH": str(ROOT), "PATH": "/usr/bin:/bin", "NO_COLOR": "1"},
            )
            if process.returncode != expect:
                stage.failures.append(
                    f"opossum {' '.join(args)} exited {process.returncode}, "
                    f"expected {expect}: {(process.stderr or process.stdout).strip()[:200]}"
                )
            return process.stdout

        opossum("init", "Awesome Checks", "--description", "Verifying opossum.")
        opossum("add", "Bravo", "https://bravo.example", "-d", "The second one.")
        opossum("add", "Alpha", "https://alpha.example", "-d", "The first one.")
        opossum("section", "add", "Tools", "--after", "Getting Started")
        opossum("add", "Tool", "https://tool.example", "-s", "Tools", "-d", "A tool.")
        opossum("add", "Copy", "https://alpha.example", "-s", "Tools", expect=2)
        opossum("rm", "https://bravo.example")
        opossum("fmt", "--check")
        opossum("toc", "--check")
        opossum("lint", "--strict")
        opossum("stats")
        opossum("ls", "--json")

        readme = (workdir / "README.md").read_text(encoding="utf-8")
        for violation in check_invariants(readme):
            stage.failures.append(f"CLI output: {violation}")
        body = [line for line in readme.splitlines() if line.startswith("- [")]
        if "- [Alpha](https://alpha.example) - The first one." not in body:
            stage.failures.append("the added entry is missing from the list")
        if any("bravo.example" in line for line in body):
            stage.failures.append("the removed entry is still in the list")
        stage.note = f"{len(body)} entries written"
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def stage_network(cache: Path):
    def run(stage: Stage) -> None:
        cache.mkdir(parents=True, exist_ok=True)
        checked = 0
        for name, url in REAL_LISTS.items():
            path = cache / f"{name}.md"
            if not path.exists():
                try:
                    request = urllib.request.Request(
                        url, headers={"User-Agent": "opossum-check"}
                    )
                    with urllib.request.urlopen(request, timeout=30) as response:
                        path.write_bytes(response.read())
                except Exception as error:
                    stage.failures.append(f"{name}: could not download ({error})")
                    continue
            checked += 1
            for violation in check_invariants(path.read_text(encoding="utf-8")):
                stage.failures.append(f"{name}: {violation}")
        stage.note = f"{checked}/{len(REAL_LISTS)} real lists"
    return run


def stage_file(path: Path):
    def run(stage: Stage) -> None:
        stage.note = str(path)
        for violation in check_invariants(path.read_text(encoding="utf-8")):
            stage.failures.append(str(violation))
    return run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--fuzz", type=int, default=2000, help="generated documents to check")
    parser.add_argument("--network", action="store_true", help="also check real lists")
    parser.add_argument("--file", type=Path, action="append", help="check a specific list")
    parser.add_argument(
        "--cache",
        type=Path,
        default=Path(tempfile.gettempdir()) / "opossum-real-lists",
        help="where downloaded lists are kept",
    )
    args = parser.parse_args(argv)

    stages = [
        Stage("unit tests").run(stage_tests),
        Stage("corpus invariants").run(stage_corpus),
        Stage("fuzz invariants").run(stage_fuzz(args.fuzz)),
        Stage("cli end to end").run(stage_cli),
    ]
    if args.network:
        stages.append(Stage("real lists").run(stage_network(args.cache)))
    for path in args.file or []:
        stages.append(Stage(f"file {path.name}").run(stage_file(path)))

    failed = [stage for stage in stages if stage.failures]
    total = sum(len(stage.failures) for stage in stages)
    print()
    if failed:
        print(f"FAILED: {total} problem(s) in {', '.join(s.name for s in failed)}")
        return 1
    print(f"all {len(stages)} checks passed in {sum(s.seconds for s in stages):.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
