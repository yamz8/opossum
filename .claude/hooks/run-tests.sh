#!/usr/bin/env bash
# PostToolUse hook: run the fast test suite after a Python file is edited.
#
# The suite takes about a second, so the feedback is immediate: an edit that
# breaks a test is reported back before the next step instead of at the end.
# Exit 2 tells Claude Code the hook found a problem and hands it the output.
#
# The full gate is still `python tools/check.py` — this hook is the fast half.
set -uo pipefail

root="${CLAUDE_PROJECT_DIR:-$(git rev-parse --show-toplevel 2>/dev/null || pwd)}"

file=$(python3 -c '
import json, sys
try:
    payload = json.load(sys.stdin)
except Exception:
    payload = {}
tool_input = payload.get("tool_input") or {}
response = payload.get("tool_response") or {}
print(tool_input.get("file_path") or response.get("filePath") or "")
' 2>/dev/null)

case "$file" in
  *.py) ;;
  *) exit 0 ;;
esac

output=$(cd "$root" && python3 -m unittest discover -q 2>&1)
status=$?

if [ "$status" -ne 0 ]; then
  {
    echo "The test suite fails after editing ${file#"$root"/}:"
    echo
    printf '%s\n' "$output" | tail -n 30
  } >&2
  exit 2
fi

exit 0
