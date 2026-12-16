# Chronicles v2 — proposal

Status: approved by the owner on 2026-10-09 (§9 records the rulings). Built as plugin 0.1.x; where this design and `template/README.md` differ (for example, legacy entries now raise nothing), the template is current. Evidence: the reference project, 3 months, 212 entries (figures in the brief that commissioned this). Plugin facts: code.claude.com/docs/en/plugins-reference (manifest, layout, `${CLAUDE_PLUGIN_ROOT}`, `bin/`), /docs/en/plugin-marketplaces (marketplace.json, `marketplace add`), /docs/en/plugins/install (scopes, cloud sessions).

## 1. Principle

**The agent is the user of chronicles.** It is the agent's own tool for answering the human correctly, for not reopening settled questions, for not re-asking what was decided, and for working at low cost. The human does not run it, review it or curate it. Humans, future developers included, read it *through* an agent.

Everything below follows from that:

- **Writing is part of the work.** The agent writes an entry when a decision or finding lands, just as it commits code. Nobody runs a command. The procedure is a **model-invoked skill**, loaded on demand when its description matches ("a decision or finding just landed"). In practice the human already stopped running `/log` weeks ago, because agents invoked it themselves. The skill can still be invoked by hand, but that is not a designed entry point.
- **Quality control is mechanical,** because nobody reviews. A check script enforces the size budget, the pointers, the fields and supersession. Reconciliation runs when a rule fires, not when the digest "feels stale". v1's claim that the digest self-prunes failed: it went from 33 to 500 lines in six weeks, because agents add lines and rarely remove them.
- **Entries are written to be found and used,** not to be browsed. That means short entries, greppable titles, a line saying what each decision changed and where, and explicit `supersedes`. In v1, 78 entries mention a correction but only 9 say `supersedes`, so a reader finds the live answer by chasing `refines` chains.
- **Orientation costs whoever reads.** About 154 subagents each read the whole digest (about 35k tokens at its peak). So only the main session orients. Workers get a brief.
- **Success is measured by the agent's outcomes** (§5), not by how complete the record is.
- **Chronicles hold facts about the project, not about the person working on it.** Test: would it still be true if someone else worked on the project? If not, it belongs in that agent's own memory, not here. This is what keeps the record portable between people.

## 2. What changes vs v1

| | v1 | v2 |
|---|---|---|
| Who writes | `/log`, a user slash command that the human was meant to run (in practice agents ran it) | The agent writes when a decision or finding lands |
| Entry point | A user command in `~/.claude/commands/` | A model-invoked skill, loaded by its description. No user command is designed in |
| Quality | Rewriting the digest was expected to prune it. Reconciliation when it "feels stale" | `chronicles-check`. Reconciliation is triggered by rule (§4.5) |
| Digest size | Unbounded in practice | A hard word budget, checked at every session start |
| Digest content | Restates binding docs | Points to binding docs. It holds state only where no binding doc exists |
| Open questions | A section, pruned by judgment | Items with ids. An entry's `closes:` removes one, and the check enforces it |
| Entry | Free prose, average 580 words | Fixed fields and a `changes:` line. Target ≤ 300 words, warning at 500 |
| Relations | `refines` mostly. `supersedes` optional | `supersedes` is required when an answer is replaced. `--who` lists later entries |
| `index.md` | A 42 KB generated file, growing about 150 KB a year | Dropped. `chronicles-check --list` prints it on demand |
| Orientation | Every session reads the digest, workers included | The main session only. Workers get briefed |
| Procedure | `~/.claude/commands/log.md`, a duplicate in the README, and a fallback in the project's CLAUDE.md | One file in the project, `.chronicles/README.md`. The plugin is a thin wrapper |
| Distribution | One user's `~/.claude`, not versioned | A git repo that is also a plugin marketplace |
| Several writers | The digest is the merge surface | One digest writer, at landing. Entries carry the digest change (§7) |

Kept from v1, because they still hold: the event log plus a view; immutable entries; a hook carries a **signal, not content** (large hook output is truncated to a preview without warning); **only a real `Read` unlocks `Write`**; appending is a new file, so it reads no history; the why-not is protected above everything else.

## 3. Layout and file formats

```
.chronicles/
  README.md          # the procedure: tool-neutral, shipped by the plugin, version-stamped
  config             # format, budget_words, authority (binding-docs map or "none"), since (v2 cutover entry)
  digest.md          # the view, under the budget
  entries/YYYY-MM-DD-HHMM-slug.md
  check              # vendored copy of chronicles-check (see Q4)
```

**Digest template**

```
# Chronicles — Digest
applied-through: 2026-10-09-1618-foundation-review-fixes   ← the newest entry reflected here
last-reconciled: 2026-10-09
authority: docs/README.md   ← binding docs; this digest points to them, never restates them

## Now                      (≤ 300 words; rewritten on every update)
What is live, what is in flight, the next step. Nothing older than the last landing.

## Open                     (each item has an id; an entry's `closes: <id>` removes it)
- [art6-basis] Art. 6 basis: consent or contract? Decides: legal. → [[2026-09-10-1409-…]]

## Rules                    (present-tense law with no binding home; with no binding docs, all current decisions live here)
- <statement>. → [[entry]]

## Gotchas                  (hazards that still bite; one line, one pointer)
- <hazard>. → [[entry]]
```

`applied-through` replaces "Last updated". It names the newest entry reflected in the digest, which is what several writers need (§7). Each open item names who decides, by role, so the agent asks the right party once and does not ask again. *Rejected:* a "Where things live" map section. The binding docs' own map (`authority:`) is that map, and a second copy drifts.

**Entry template.** The field lines sit directly under the H1, not in YAML front matter. That keeps the H1 on line 1 for `head -1` and keeps every field greppable as `^field:`.

```
# 2026-10-09 1327 — Approval keeps a status the member set (reverses §10.5 revert)
kind: decision              # decision | finding | correction | event
changes: docs/architecture/phase-0-architecture.md §10.5; task 0803   # or "chronicles only"
supersedes: entries/2026-09-10-2230-review-sweep-28-rulings.md       # repeatable; required when an answer is replaced
                            # the three lines above are required (supersedes: when an answer is replaced); the rest are optional
refines: …                  # optional; only when the earlier answer still stands
closes: status-after-approval   # open-item ids this answers
opens: …                    # new open-item ids, with the line to add: `opens: id — question — decides: role`
missed: …                   # kind: correction only — the entry an agent overlooked (feeds metric M2)

The answer in one or two sentences, stated as the current fact.

**Why:** the question and what made it uncertain.
**Rejected:** <alternative> — <reason>. (One line each. This is the part nothing else records.)
**Evidence:** commit, command, or measurement — for findings.
```

Rules for retrieval:
- **The title answers the question.** Use the nouns someone would grep for, 6 to 20 words. A bare label fails.
- **One question per entry.** A batch of rulings can share an entry only if it gives each item its own `closes:`/`supersedes:` line.
- **Target ≤ 300 words.** The detail belongs in the artefact that `changes:` names.

**The index is dropped.** Agents find entries by title, with `grep -l` or `ls entries | grep`, and through the digest's pointers. No agent reads a 42 KB list. A human asks the agent, or runs `chronicles-check --list`, which prints the same newest-first list in a split second. Dropping it also removes a regenerate step and a merge rule. *Rejected:* splitting it per year. That keeps a file nobody reads, and keeps its maintenance.

## 4. The procedure (`.chronicles/README.md`, tool-neutral)

**4.1 Orient (main session only).** On the start signal, read `digest.md`. Do not read entries in order to orient. A worker or subagent does **not** read the digest. Its brief carries the digest lines and the entry paths its task needs. A project's CLAUDE.md or AGENTS.md pointer must say "main session" in so many words: subagents load CLAUDE.md, and an unscoped "read the digest first" is how 154 workers paid for it.

**4.2 Before relying on an entry,** run `chronicles-check --who <entry>`, or grep for its filename in `entries/`, to find later entries that supersede or refine it. Before asking the human anything, grep the titles and the Open list. If the answer exists, use it and cite it.

**4.3 Write an entry when one of these lands:** a ruling by the human; a change to a binding doc; a hypothesis confirmed or killed with evidence; a correction of something already recorded; a hazard that cost time and will recur. Write it in the same commit as the change, or right after it if the project's convention says so. Routine work, steps with no outcome, and anything git, the code or a doc already says cheaply all get **no entry**. Only the session that lands work writes entries: a worker reports its candidate entry text, or writes the entry file in its own branch, and never touches the digest.

**4.4 Apply to the digest** (the landing session): read `digest.md`, then apply every entry newer than `applied-through`. Process `closes:` (remove the item), `opens:` (add it), new rules and gotchas (one line with a pointer), and any pointer that now aims at a superseded entry (re-point it). Rewrite `## Now`. Drop a line that has graduated to a binding doc, a test or a CLAUDE.md rule. Set `applied-through`. Run the check. Commit only on exit code 0.

**4.5 Reconcile when a rule fires,** not on a feeling: the check exits 1 with E1 (over budget); `--metrics` shows 50 entries since `last-reconciled`; or the start signal reports errors that 4.4 cannot fix. Reconciliation **never reads all entries**: at 123k words they do not fit in one context. It starts from the current digest. For each line, it confirms the pointer is still the live answer with `--who`. It reads the entries since `last-reconciled`. It removes closed, retired and graduated lines until the digest is under 85% of the budget. A subagent may do this. The landing session then reviews the diff and runs the check.

## 5. `chronicles-check` (spec only)

It is Python 3, standard library only, and reads `.chronicles/` from the current directory. Entries before `config: since` are legacy: they are immutable history that cannot be fixed, so the check raises nothing on them (ruled at adoption, after two projects hit unfixable legacy errors). The cutover map is still checked.

**Errors** (exit 1):
- **E1** — the digest is over `budget_words`. Default 3,000 words, about 4k tokens.
- **E2** — a pointer does not resolve: a `[[slug]]`, an `entries/` path, or the file part of a `changes:` or `authority:` path. Sections (§) are not checked. An entry's `changes:` path also resolves if git history shows it once existed (any commit on any ref; without git, only the current tree counts), because immutable entries must not stop the project from moving or deleting files; digest and `authority:` paths must exist now.
- **E3** — a v2 entry is malformed: the H1 is not `# YYYY-MM-DD HHMM — title`; the filename's date and time differ from the H1's; `kind:` or `changes:` is missing; or `kind: correction` has neither `supersedes:` nor `missed:`.
- **E4** — a `supersedes:`/`refines:` target is missing or is the entry itself. (Not "newer than the entry": entries carry the event's time, so a later-written entry may rightly refine one stamped after it.)
- **E5** — an Open item has no id, or a duplicate id; or an entry at or before `applied-through` closes an id that is still listed.
- **E6** — a digest line points to a superseded entry and not also to the entry that supersedes it. This is the live answer, found mechanically.

**Warnings** (exit 0; with `--strict`, exit 1):
- **W1** — the digest is over 85% of its budget.
- **W2** — an entry is over 500 words.
- **W3** — an entry's text says it reverses or corrects something ("reversal", "supersedes", "was wrong", "no longer"), but it has no `supersedes:`/`refines:`.
- **W4** — entries newer than `applied-through` exist. Their changes are not in the digest yet.
- **W5** — an Open item is older than 30 days. Close it, or confirm it is still open.
- **W6** — a title has fewer than 6 words or more than 160 characters.

**Exit codes:** 0 when clean or warnings only; 1 for any error (or any warning with `--strict`); 2 when it cannot run (no `.chronicles/`, unreadable `config`, unknown `format`).

**Output:** one line per finding (`E2 digest.md:41 [[foo]] does not resolve`), then one summary line. **Modes:**
- `--signal` — at most 4 lines for the hook: the entry count, the digest's words against its budget, the open-item count, and error and warning counts with "reconcile due" when E1 fires.
- `--list` — the old index, printed to the terminal.
- `--who <entry>` — the entries that supersede, refine or close it.
- `--metrics` — see below.

**Metrics** (measures of how the agent does, all cheap):
- **M1 — orientation cost:** the digest's words × 1.35 tokens, from `--metrics`. Goal: under budget, and flat over time.
- **M2 — reopened questions** (a weak signal: it counts only the misses an agent reports about itself): the number of `kind: correction` entries with `missed:` per month, from `--metrics`. Each one is a case where the agent re-decided or re-asked something already recorded, and the human had to correct it. Goal: falls towards 0.
- **M3 — worker digest reads:** subagent transcripts that `Read` `digest.md` in a week. A periodic pass gets this by scanning `~/.claude/projects/<project>/` transcripts. It is not in the check, because it reads outside the repo. Goal: 0.

## 6. Plugin packaging

The source of truth is this folder, as a git repo that is both a plugin and its own single-plugin marketplace:

```
chronicles/
  .claude-plugin/plugin.json        # name "chronicles", version
  .claude-plugin/marketplace.json   # plugins: [{ name: "chronicles", source: "./" }]
  skills/record/SKILL.md            # model-invoked: description = "a decision, ruling or finding just landed, or the start signal says reconcile due"
  skills/init/SKILL.md              # model-invoked when asked to set up, adopt or upgrade chronicles in a project
  hooks/hooks.json                  # SessionStart → "${CLAUDE_PLUGIN_ROOT}"/scripts/signal.sh
  scripts/signal.sh                 # [ -d .chronicles ] || exit 0; runs check --signal; ≤ 4 lines
  scripts/chronicles-check          # the canonical checker
  template/README.md, digest.md, config   # what init ships into a project
  docs/rationale.md                 # today's README rationale (the four facts), for maintainers
```

- **The skills are model-invoked, not commands.** Their descriptions say *when* (a ruling, a binding-doc change, a confirmed or killed hypothesis, a correction, "reconcile due" in the signal). The model loads one on demand, so its text costs nothing until a decision lands. No `commands/` directory ships. A skill can still be typed as `/chronicles:record`, but nothing in the design relies on that.
- **The skills are thin.** `record` says: read `.chronicles/README.md` and follow §4.3–4.4. `init` copies the template and the checker into the project, stamped with the plugin version. On upgrade, it replaces only stamped files. The procedure is never written into a skill, so the project copy is the only copy an agent follows.
- **The hook runs no agent and injects no content.** It prints the bounded `--signal` lines, plus "main session: read `.chronicles/digest.md`; subagents: do not".
- *Rejected:* `bin/` for the checker. It would put the checker on the PATH, but the plugin docs say claude.ai and Cowork refuse to install a plugin that has `bin/`. The skills call it by `${CLAUDE_PLUGIN_ROOT}` instead, or call the vendored copy.
- **Install.** Run `claude plugin marketplace add <owner>/chronicles`, then `claude plugin install chronicles@chronicles --scope project`. Project scope commits the enable to `.claude/settings.json`, but each collaborator still runs the install once.
- **Cloud sessions do not load plugins** that a repo enables. That is why the procedure and the checker live in `.chronicles/`: any agent, or any human, can follow `README.md` and run `.chronicles/check` without the plugin.

## 7. Several writers

**Mechanism: entries carry the change; the digest has one writer at a time, and it is rebuilt, never merged.**
- Anyone writes entries. They are new files, so they never collide.
- Only the session that lands on the trunk changes the digest, by applying the entries newer than `applied-through` (§4.4). Workers and branches leave it alone.
- When two landings race and `digest.md` conflicts, **do not resolve the hunks.** Take the trunk's digest, then re-apply your own entries newer than its `applied-through`. The input is in the entries, so the result does not depend on who landed first. W4 catches entries that nobody applied.
- **Trade-off:** a branch's digest lags until it lands, and an entry must carry enough (`closes:`, `opens:`, the rule line) to be applied by someone who did not write it.
- *Rejected:* one file per open item. It avoids conflicts, but orientation then reads N files or a generated roll-up, and the regenerate step comes back.
- *Rejected:* a lock file. It does not work across clones.
- *Rejected:* an append-only digest. Growth comes back, and growth is the failure being fixed.

## 8. Migration

**A project (212 entries, today's digest and index):**
1. Install the plugin and ask the agent to adopt chronicles v2. The `init` skill loads in adopt mode. It writes `README.md`, `config` (`since:` = the cutover entry, `authority:` = the binding-docs map) and `check`. **No entry is edited.**
2. Write the cutover entry, `kind: event`, which records the move to v2. Its body holds a **supersession map**: lines of the form `superseded: entries/A by entries/B`, found by a subagent pass over the 78 entries that mention a correction. The checker reads these lines as if they were `supersedes:` lines on B. This is how history gains explicit supersession without rewriting it.
3. Reconcile once into the v2 digest template: ids on Open items, Rules that point to binding docs instead of restating them, `applied-through` set. Run the check until it exits 0.
4. Delete `index.md`. Git keeps it, and `--list` replaces it. Remove the index snippet and the "generated files" mention from the project's CLAUDE.md. Shrink its "Recording decisions" section to one pointer: the main session orients from the digest, and the procedure is `.chronicles/README.md`.

**This user's global setup**, in this order, so that no session sees two start signals:
1. `git init` this folder and lay it out as in §6. `log.md` becomes `template/README.md`, the README's rationale becomes `docs/rationale.md`, and `migrate-v1.sh` is kept under `scripts/`.
2. `~/.claude/commands/log.md` is removed at once (ruled: nobody runs it). Until the plugin lands, the project's CLAUDE.md fallback and the old SessionStart hook carry the work.
3. Install the plugin and adopt the reference project. Watch one week of sessions: the signal shows, writes happen without a command, and the check stays at 0.
4. Then remove the chronicles SessionStart hook from `~/.claude/settings.json`. Replace the global CLAUDE.md "Chronicles" section with one line: chronicles come from the `chronicles` plugin, and the procedure is in each project's `.chronicles/README.md`. Re-check the other global texts that name chronicles (the `manager-mode` and `memory-routing` skills) so they agree with v2 on two points: only the main session orients, and what the digest holds. Commit each change in `~/.claude` with its reason.

## 9. Rulings (2026-10-09)

All seven recommendations below were accepted as written. Also ruled: only `kind`, `changes` and `supersedes` (when an answer is replaced) are required entry fields; the rest are optional.

1. **Digest budget.** *Recommend 3,000 words, set per project in `config`.* The rebuilt digest is 4,510 words, and much of it restates the binding docs. 3,000 forces pointers instead.
2. **Drop `index.md`.** *Recommend dropping it,* with `--list` as the replacement. The alternative is a per-year split that nobody reads.
3. **Where the entry is committed.** *Recommend the same commit as the change it records.* A ruling with no code gets its own commit. The reference project's separate `Log …` commit would become optional.
4. **Ship the checker into each project.** *Recommend yes,* as a version-stamped vendored copy, so that cloud sessions, CI and collaborators without the plugin can run it. The cost: one more file for `init --upgrade` to keep current.
5. **A git pre-commit hook that runs the check.** *Recommend no by default.* It would block humans' unrelated commits over a digest warning. The agent runs the check before committing (§4.4), and the session signal reports drift.
6. **Naming.** `migrate-v1.sh` already calls today's folder format "v2". *Recommend `format: 3` in `config`,* and "Chronicles v2" only as the product name. Otherwise the two v2s will be confused.
7. **Repo visibility.** *Recommend private* until the reference project has run a month on it. Then decide whether to publish. *Resolved: published in December 2026.*
