---
name: init
description: Use when asked to set up, adopt, upgrade or migrate chronicles (project memory in .chronicles/) in a project - a new project with no .chronicles/, an existing project whose .chronicles/ has the old index.md format and no config, or one whose .chronicles/README.md or check carries an older chronicles-version stamp than this plugin.
---

# Set up, adopt or upgrade chronicles

Plugin files to copy from: `"${CLAUDE_PLUGIN_ROOT}"/template/` (`README.md`, `digest.md`,
`config`) and `"${CLAUDE_PLUGIN_ROOT}"/scripts/chronicles-check`. Work from the project root.
Pick the mode by what exists.

## Bootstrap (no `.chronicles/`)

1. Create `.chronicles/` and `.chronicles/entries/`.
2. Copy `template/README.md`, `template/digest.md` and `template/config` in. Copy
   `scripts/chronicles-check` to `.chronicles/check` and `chmod +x` it. Set `authority:` in
   `config` to the project's binding-docs map, or leave `none`. Set `last-reconciled:` in the
   digest to today.
3. Add one pointer to the project's CLAUDE.md or AGENTS.md: "Main session only: read
   `.chronicles/digest.md` at start. Subagents do not. The procedure is
   `.chronicles/README.md`." The words "main session" must appear.
4. Run `.chronicles/check`; it must exit 0.

## Adopt (an existing v1 project: `.chronicles/` has `digest.md`, `entries/`, `index.md`, no `config`)

1. Copy `README.md` and `check` in as above. Write `config`: `format: 3`, `budget_words`,
   `authority:` (the binding docs' map), and `since:` set to the cutover entry you will write
   next (use its planned file name).
2. **Never edit an existing entry.** Delete `index.md` (git keeps it; `check --list`
   replaces it). Remove the index snippet and the "generated files" mention from the project's
   CLAUDE.md, and shrink its recording section to the one pointer in Bootstrap step 3.
3. Run `.chronicles/check`. Expect errors on the old digest; that is what step 4 fixes.
4. Tell the human what is next; do not do it inline. It needs a subagent pass and a review,
   and is specified in `${CLAUDE_PLUGIN_ROOT}/docs/design-v2.md` section 8:
   - Write the cutover entry (`kind: event`) whose body holds the **supersession map**: lines
     `superseded: entries/A by entries/B`, found by a pass over the entries that mention a
     correction. The checker reads them as `supersedes:` on B.
   - **Reconcile** the digest once into the v2 template (ids on Open items, Rules that point
     to binding docs instead of restating them, `applied-through` set) until the check exits 0.

## Upgrade (`.chronicles/` already has `config`)

Replace only files that carry a `chronicles-version:` stamp (`README.md`, `check`), and only
when the plugin's stamp is newer. Never touch `config`, `digest.md` or `entries/`. Then run
`.chronicles/check` and report the result.
