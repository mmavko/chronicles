# Chronicles Workflow — v1 (single-file), archived

> **Historical record.** This is the original "v1" Chronicles approach, kept for reference.
> It has been superseded by the v2 `.chronicles/` folder design — see [README.md](README.md).
> Nothing here is live anymore; this document just preserves what v1 was and why it changed.

## What v1 was

A single Markdown file, `chronicles.md`, at the project root — a dense, append-mostly log
of *what happened and why* across sessions, with a "Current State" header overwritten each
time. The same three moving parts as v2 (a SessionStart hook, a `CLAUDE.md` section, and a
`/log` command), but the hook **injected the whole file's content** at session start, and
everything lived in one file.

```
# Chronicles
Last updated: YYYY-MM-DD

## Current State
[Overwrite every time. What is actively being worked on, the immediate next step, and
any open questions that are blocking or shaping the work.]

## Chronicle

### YYYY-MM-DD — brief title
[What was the motivation/question driving this work. What was tried. What it revealed.
What was decided and why. Causal language. No padding.]

### YYYY-MM-DD — earlier entry
...
```

## The three components (verbatim)

### 1. SessionStart hook (`~/.claude/settings.json`)

`cat`-ed the entire file into context when present:

```json
{
  "hooks": {
    "SessionStart": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "[ -f chronicles.md ] && { echo '### Project Chronicles ###'; cat chronicles.md; } || true"
          }
        ]
      }
    ]
  }
}
```

### 2. Global instructions (`~/.claude/CLAUDE.md`)

Section titled **"## Research Chronicles"**:

> Projects may contain a `chronicles.md` file tracking research history, findings, and
> decisions across sessions. Use `/log` to create or update it. When the file is present
> it's automatically injected at session start by a `SessionStart` hook — so it's already
> in context; **absorb** it to orient yourself, no need to re-`Read` it (only do so if it
> isn't already present). Proactively suggest running `/log` when a session has produced
> significant findings or decisions worth preserving.

### 3. The `/log` command (`~/.claude/commands/log.md`)

```markdown
Update the project's `chronicles.md` to extend the historical record with anything
significant that happened since the last entry.

## Purpose

Chronicles is persistent project memory for AI agents. Its goal: a fresh agent starting
a new session should understand the project's current state, the key decisions and their
motivations, and the arc of how it got here — without the user re-explaining anything.
It simulates continuity across technically separate sessions.

## Steps

1. **Read `chronicles.md` from disk** (if it exists). Always a fresh read — do not use any
   session-start injected version, which may be stale.
2. **Identify what's genuinely new** since the last chronicle entry: significant
   decisions, confirmed/killed hypotheses, pivots, important discoveries. Ignore routine
   work, trivial sequential steps, and anything without a meaningful outcome.
3. **Determine entry shape:** One session may produce zero new entries (nothing
   significant) or several (multiple distinct inflection points). Do not produce one
   entry per session — carve by *what happened in the project*, not by session boundaries.
4. **Merge and write:** Add new entries at the top of the Chronicle section. If a recent
   entry can be cleanly extended or tightened to absorb related new information (avoiding
   near-duplicates), do that instead of adding a new one. Update Current State. Write the
   file.

## File format

(see the template at the top of this document)

## Writing rules

- **Timestamps reflect project events**, not when `/log` was run.
- **Motivation first:** each entry must capture *why* this work happened — what question
  was being answered, what was uncertain. Outcome alone is not enough.
- **Append-mostly:** newest entries at top; old entries are permanent except recent ones
  may be tightened to avoid near-duplication.
- **Significant only:** pivots, decisions with rationale, hypotheses confirmed or killed,
  important discoveries. Omit: routine steps, trivial iterations, work with no meaningful
  outcome.
- **Dense, AI-optimized:** written for token efficiency and agent comprehension, not
  human narrative flow. No prose padding. Causal connectives over full sentences where
  possible.

## After writing

Report in one sentence what was added or changed.
```

## Why v1 was replaced

Two compounding failures, both rooted in the hook **carrying content**:

1. **Truncated injection lied.** Once `chronicles.md` grew past ~2KB, the harness truncated
   the hook output to a small preview (saving the rest to a file) — but the agent behaved
   as if it had the whole file. Silent context loss.
2. **You can't update a file you never really read.** Edit/Write require a genuine prior
   `Read` in the same session; a hook injection doesn't count. Because the preview made the
   agent *think* it already had the file, it skipped the disk read, and updating chronicles
   became impossible.

And structurally, the single file only ever **grew** — orientation re-read the entire
history every session, and decayed facts diluted the load-bearing ones with no way to
demote them.

v2 fixes all three: the hook signals **presence only** (never content), so the agent always
does a real `Read`; and memory is split into a **lossless append-only `entries/` log** plus
a **small rewritten-in-place `digest.md`**, so orientation cost is bounded by live invariants
rather than total history. Full rationale and setup: [README.md](README.md).
