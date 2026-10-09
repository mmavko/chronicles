#!/bin/sh
# SessionStart hook: a bounded signal, never content. Silent without .chronicles/.
[ -d .chronicles ] || exit 0
root="${CLAUDE_PLUGIN_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}"
python3 "$root/scripts/chronicles-check" --signal 2>&1 | head -n 3
echo "main session: read .chronicles/digest.md; subagents: do not"
exit 0
