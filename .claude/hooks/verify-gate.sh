#!/usr/bin/env bash
# Stop hook: refuse to end the turn while the verification gate is failing.
#
# The PostToolUse hook runs the fast suite after each edit; this one runs the
# actual gate (tests + corpus + fuzzing + an end-to-end CLI run) before the
# turn is allowed to finish, so "looks done" is never the only signal.
#
# It only runs when there is uncommitted work in the code, so answering a
# question or editing docs does not pay for it. Exit 2 blocks the stop and
# hands the output back to Claude; Claude Code stops honouring the block
# after 8 consecutive attempts, so a genuinely stuck gate cannot trap a turn.
set -uo pipefail

root="${CLAUDE_PROJECT_DIR:-$(git rev-parse --show-toplevel 2>/dev/null || pwd)}"
cd "$root" || exit 0

# Nothing to verify unless the code, the tests or the tooling changed.
changed=$(git status --porcelain -- opossum tests tools 2>/dev/null)
if [ -z "$changed" ]; then
  exit 0
fi

seeds="${OPOSSUM_STOP_FUZZ:-500}"
output=$(python3 tools/check.py --fuzz "$seeds" 2>&1)
status=$?

if [ "$status" -ne 0 ]; then
  {
    echo "The verification gate is failing, so the work is not done yet."
    echo
    printf '%s\n' "$output"
    echo
    echo "Fix the cause and re-run: python3 tools/check.py"
    echo "Reproduce a fuzz failure with:"
    echo '  python3 -c "from tests.generator import document; print(document(SEED))"'
  } >&2
  exit 2
fi

exit 0
