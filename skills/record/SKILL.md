---
name: record
description: Use when a decision, ruling or finding just landed in a project that has a .chronicles/ folder (the human decided something, a binding doc changed, a hypothesis was confirmed or killed, something recorded was corrected, or a hazard cost time and will recur), or when the session-start signal says "reconcile due" or the check reports errors. Writes the chronicle entry and updates the digest. Not for routine work.
---

# Record to chronicles

The procedure lives in the project, not here. Do this:

1. Read `.chronicles/README.md` and follow it: section 3 to write the entry, section 4 to
   apply it to the digest, section 5 if the signal says "reconcile due".
2. Write the entry in the same commit as the change it records.
3. Only the session that lands work edits `digest.md`. A subagent or worker reports its
   candidate entry text and does not touch the digest.
4. Run `.chronicles/check` (or `"${CLAUDE_PLUGIN_ROOT}/scripts/chronicles-check"` if the
   vendored copy is missing). Commit only on exit code 0.

If the project has no `.chronicles/README.md`, use the `init` skill first.
