#!/usr/bin/env bash
# PostToolUse hook: lint an awesome list right after it is edited.
#
# The skill tells Claude to run 'opossum lint' before finishing, but an
# instruction is advisory. This makes it deterministic: if an edit leaves the
# list with a lint *error* — a dead anchor, a duplicate link, a missing
# description — the turn gets the failure back immediately.
#
# Warnings are deliberately not reported. Real lists carry warnings, and a
# hook that nags on every style nit trains everyone to ignore it.
set -uo pipefail

command -v opossum >/dev/null 2>&1 || exit 0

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
  *.md|*.markdown) ;;
  *) exit 0 ;;
esac
[ -f "$file" ] || exit 0

# Only act on files that actually are awesome lists.
python3 - "$file" <<'PY' || exit 0
import re, sys
text = open(sys.argv[1], encoding="utf-8", errors="replace").read()
looks_like_a_list = re.search(r"^#\s+.*awesome", text, re.IGNORECASE | re.MULTILINE) or re.search(
    r"^##\s+(contents|table of contents)\s*$", text, re.IGNORECASE | re.MULTILINE
)
sys.exit(0 if looks_like_a_list else 1)
PY

output=$(opossum lint --path "$file" 2>&1)
status=$?

# 1 means lint found errors; 2 means opossum could not read the file at all,
# which is not something the edit caused.
if [ "$status" -eq 1 ]; then
  {
    echo "opossum lint reports errors in ${file}:"
    echo
    printf '%s\n' "$output" | grep -E "error:" | head -n 20
    echo
    echo "Fix these before finishing. 'opossum fmt' and 'opossum toc' handle the mechanical ones."
  } >&2
  exit 2
fi

exit 0
