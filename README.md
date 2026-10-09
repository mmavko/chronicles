# Chronicles Workflow

A mechanism for giving AI coding agents (e.g. Claude Code) **persistent project memory
across sessions** — so a fresh agent can pick up the current state, the key decisions, and
the arc of how a project got there without the human re-explaining anything. As a bonus,
the record is human-readable: you can browse your own project history months later.

It builds on Claude Code's **hook system** — scripts the harness runs at defined points in
a session, whose output is fed into the agent's context. In particular the **SessionStart
hook** runs once when a session begins and can prepopulate context before the agent does
anything. That's the entry point this workflow hangs off of.

It's three small pieces working together:

1. A **SessionStart hook** that tells the agent project memory *exists*.
2. **Global instructions** (`CLAUDE.md`) describing how to read it and when to update it.
3. A **`/log` slash command** that creates the structure, writes entries, and curates the digest.

---

## The model

Project memory lives in a `.chronicles/` folder structured as an **append-only event log
plus a materialized view** — the same shape as event sourcing, chosen because the two
parts have irreconcilable requirements (the log must be lossless and grow forever; the
view must stay small and current), and no single structure gives you both.

```
.chronicles/
  digest.md                       # the VIEW: current state, invariants, load-bearing pointers
  entries/
    2026-06-08-1400-pure-projection-engine.md    # the LOG: one immutable event per file
    2026-06-12-0930-phase-2-per-day.md
    ...
  index.md                        # auto-generated one-liner-per-entry, newest first (read on demand)
```

- **Entries** record **events** — dated, immutable, "we tried X, it failed because Y, so
  we chose Z." The *why*, and above all the *why-not*. They are the full, lossless history;
  they grow forever and are read on demand.
- **The digest** records **state** — undated current law: what's in flight, the invariants,
  the gotchas that still bite, and pointers to the entries that established them. It is
  rewritten in place on every update, so it self-prunes and stays small.
- **The index** is the full chronological table of contents — one auto-generated line per
  entry, newest first. It's mechanically derived from each entry's title (never
  hand-edited), so it can't drift, and it's read on demand when the agent needs an entry
  the digest doesn't already point to.

These aren't a long version and a short version of the same thing — they answer different
questions ("what happened?" vs. "what's true now?"). A digest line never *restates* an
entry; it states the current invariant and *points* to the entry that holds the reasoning.

Entries are **immutable**: written once, never edited. A decision that refines or
supersedes an earlier one is a *new* entry that references the old — corrections are new
events, not rewrites of history.

---

## Rationale: why it's built this way

The design turns on four facts about how agents and the harness behave. Get any of them
wrong and the workflow either silently loses information or grows until it's unaffordable.

### 1. A hook must not carry large content

When a hook prints a large payload, the harness truncates it to a small preview and saves
the rest to a file:

```
Output too large (13KB). Full output saved to: .../hook-...-stdout.txt
Preview (first 2KB):
<only the first slice>
```

If the hook injected memory content directly, the agent would behave as if it had the
**whole** thing when it really had a slice — silent context loss, the worst kind, because
nothing signals it. So the hook carries a *signal*, not content: presence plus bounded
metadata (entry count, digest's last-updated). The agent fetches what it needs itself.

### 2. Only a real `Read` unlocks `Write`

Edit/Write tools require a genuine prior `Read` of a file *in the same session* (this is
also a staleness guard). Content arriving through a hook would **not** count — even piping
a whole file in wouldn't let the agent update it without reading from disk first. So
content-injection is a dead end twice over: it can't satisfy the write prerequisite, only
fake having done so. Carrying a signal forces a real `Read`, which both orients the agent
and unlocks later writes.

### 3. Growth is the real adversary — and it attacks at two moments

A single ever-growing file fails on cost, in two distinct places:

- **At orientation** (every session): the agent must `Read` the memory to orient. One big
  file pulls the entire growing history into context *every session* — the dominant cost.
- **At write time** (`/log`): appending to one file means reading it first (constraint 2),
  so each log eventually costs tens of thousands of tokens just to add a line.

The folder structure defeats both, each by a different mechanism:

- **Orientation reads only `digest.md`** — bounded by the number of live invariants, not by
  project age. The history isn't in the file you read to orient.
- **Adding an entry is a `Write` to a new path** — a new file has nothing to read first, so
  appends cost **zero** history read no matter how large the archive grows.

### 4. Reads should be random-access, not all-or-nothing

When the agent *does* need history (deciding whether a new entry supersedes an old one,
or checking whether a question was already settled), one file forces an all-or-nothing /
contiguous-tail read. One file per entry makes reads **precise**: the agent opens exactly
the entries it needs, anywhere in history, judging relevance from the filename (date) and
the digest's pointers *before* opening a body. The digest's invariants double as an index
into the archive for the reopen-risk case — "settled at `entries/2026-06-08-1400…`" — so
the agent reads one entry instead of scanning.

### Why each part is where it is

- **Presence-only hook**, never content (constraints 1–2). The "(not yet read)" framing
  actively prevents false confidence.
- **Auto-read the digest, don't ask.** The global instructions have the agent *mention*
  the chronicles and then proactively read `digest.md` — not ask permission. A read the
  user must approve defeats zero-friction continuity. (A trivial one-off may skip it.)
- **Heavy procedure in the slash command, not `CLAUDE.md`.** Slash commands are
  **lazy-loaded** — their text enters context only when invoked. The write procedure is
  detailed and used occasionally; in `CLAUDE.md` it would tax *every* session of *every*
  project forever. So `CLAUDE.md` holds only the lightweight read/orient behavior; `/log`
  owns the rest.
- **Append vs. rewrite-in-place.** Entries are *appended* (lossless, grow forever);
  the digest is *rewritten* (self-pruning, bounded). The two failure modes — runaway growth
  and information loss — are each structurally excluded by the operation chosen for its part.
- **Compaction is safe here.** The digest can be curated as ruthlessly as you like, because
  nothing is ever destroyed — the entry holding any dropped line's reasoning is immutable
  and permanent. Eviction from the view, not deletion from the record.

---

## The curation policy (what earns a line, and where)

A chronicle is a cache of reasoning, and like any cache it needs eviction. The eviction
key is **"the cheapest place this fact could otherwise live."** Keep in the chronicle only
what has no cheaper home — the *why*, and above all the *why-not*.

1. **Record what's expensive to reconstruct, not what happened.** The test isn't "is it
   true / did it happen" — it's "could a future session cheaply re-derive this from the
   code, tests, git, or docs?" If yes, it doesn't need a chronicle line. Git already holds
   the *what* and *when*; the chronicle's job is the *why* and *why-not*.
2. **Value decays as the artifact solidifies.** Once a decision is embodied in a passing
   test, a doc, or a CLAUDE.md rule, its digest line has *graduated* — shrink it to a
   pointer. Decayed ≠ wrong; it has just moved to a cheaper home. (The entry stays; only
   the digest line shrinks.)
3. **Protect the rejected alternative above all.** "We chose X" is cheap to re-derive; "we
   chose X and rejected Y because Z" is what stops a future session from reopening a
   settled question and burning a day. Why-nots live permanently in entries (entries are
   never compacted); the digest points to them where reopening is a risk.
4. **One source of truth.** A fact lives in exactly one place. The digest states current
   law and *points*; it never restates an entry. Duplication is the signal a line has
   graduated.
5. **Separate the durable from the dated.** Invariants (timeless law) belong in the digest;
   events (what happened on a date) belong in entries. This is materialized as two parts of
   the folder rather than two sections of a file.
6. **Resolved questions become tombstones.** An "asked here / answered there" pair leaves
   only its answer in the digest's invariants; the deliberation stays in the entries. Keep
   the *path* only when the path itself is a reusable lesson.

---

## Setup

### 1. SessionStart hook

In `~/.claude/settings.json`:

```json
{
  "hooks": {
    "SessionStart": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "[ -d .chronicles ] && { echo '### Project Chronicles present (not yet read) ###'; echo \".chronicles/ - $(ls .chronicles/entries 2>/dev/null | wc -l | tr -d ' ') entries; digest $(grep -m1 'Last updated' .chronicles/digest.md 2>/dev/null)\"; echo 'Read .chronicles/digest.md to orient; read entries/ on demand, only what is relevant.'; } || true"
          }
        ]
      }
    ]
  }
}
```

Fires only when `.chronicles/` exists. Output is bounded, so it never truncates.

### 2. Global instructions

In `~/.claude/CLAUDE.md`:

```markdown
## Chronicles

Projects may keep cross-session memory in a `.chronicles/` folder: `digest.md` (current
state, invariants, and load-bearing decision pointers) plus an `entries/` folder of
immutable dated entries that hold the full history. Use `/log` to create or update it —
including bootstrapping the whole structure the first time it's run in a project. A
`SessionStart` hook surfaces only the folder's *presence* and metadata (entry count,
digest last-updated) — **not** any content — so when you see that signal, nothing
chronicle-related is yet in context. In your first response, mention that the project has
chronicles, then proactively `Read` `.chronicles/digest.md` to orient before substantive
project work (a trivial one-off question may not warrant it). Read individual files from
`.chronicles/entries/` **on demand** — only the ones relevant to the task; never read them
all just to orient. Proactively suggest running `/log` when a session has produced
significant findings or decisions worth preserving.
```

### 3. The `/log` command

In `~/.claude/commands/log.md`. It handles three things: **bootstrap** the `.chronicles/`
structure on first run; the **common path** (write a new entry as a fresh file, then
rewrite the digest in place); and a rare **reconciliation path** (rebuild the digest from
all entries when it has drifted). Key rules it encodes:

- First run with no `.chronicles/`: create `.chronicles/` and `entries/`, write the initial
  `digest.md`, and seed entries for decisions already visible in the project — using
  project-event dates, not today's.
- Add an entry = create `entries/YYYY-MM-DD-HHMM-slug.md` (clean `Write`, zero history read).
- Update the digest = rewrite `digest.md` in place; promote new invariants/gotchas as
  pointers, drop graduated and resolved lines.
- Regenerate `index.md` with a fixed command (below) — never hand-assembled, so it can't
  drift. It reads entries on the filesystem, not into the agent's context, so it's free.
- Read existing entries only when deciding supersession or checking a settled question —
  never all of `entries/` on a normal run.
- Entries are immutable; supersede with a new entry, don't edit old ones.
- Writing rules: project-event timestamps; motivation-first; protect the *why-not*; one
  source of truth; human-readable prose (token thrift is no longer the priority, since
  reads are selective) — but still no padding.

#### digest.md format

```
# Chronicles — Digest
Last updated: YYYY-MM-DD
Last reconciled: YYYY-MM-DD

## Current State
[Overwritten every time: what's actively being worked on, the immediate next step, and
any open questions shaping the work.]

## Invariants & Locked Decisions
- The engine is a pure projection over persisted facts. → entries/2026-06-08-1400-pure-projection-engine.md

## Gotchas (still bite)
- CF Pages caches JS ~4h; always deploy via deploy.sh. → entries/2026-06-09-1100-cf-cache.md

## Open Questions
[Live and unresolved only.]
```

#### entry format

The H1 is harvested into `index.md`, so it must **stand alone as a one-line summary** — descriptive, not a bare label.

```
# YYYY-MM-DD HHMM — concise descriptive title

[One- or two-sentence summary as the opening paragraph.]

**Why:** the question or uncertainty that drove this work.
**What was tried / decided:** the path and the outcome.
**Why not <alternative>:** the rejected option and the reason. Protect this above all.

[refines/supersedes: entries/YYYY-MM-DD-HHMM-slug.md]   ← only when applicable
```

#### index.md regeneration

`/log` rebuilds the index with this exact command after writing entries — deterministic, so it never drifts, and it reads entries on the filesystem rather than into the agent's context:

```bash
{
  echo "# Chronicles — Index"
  echo "_Auto-generated by /log — do not hand-edit._"
  echo
  for f in $(ls .chronicles/entries/*.md 2>/dev/null | sort -r); do
    title=$(sed -n 's/^# //p' "$f" | head -1)
    echo "- [$title](entries/$(basename "$f"))"
  done
} > .chronicles/index.md
```

Produces newest-first lines like `- [2026-06-08 1400 — Pure-projection engine chosen](entries/2026-06-08-1400-pure-projection-engine.md)`.

---

## Usage

- **Starting a session** in a project with `.chronicles/`: the agent sees the presence
  signal, mentions it, and reads `digest.md` to orient — pulling individual entries only
  if a task needs them.
- **During work**: nothing special — just work.
- **After meaningful progress**: run `/log` (the agent may also suggest it). First run
  bootstraps the structure; later runs add an entry and refresh the digest.
- **When the digest feels stale or cluttered**: run a reconciliation pass (read all entries,
  rebuild the digest). Rare and deliberate — never part of a normal `/log`.
- **Next session**: continuity, with no re-explaining.

## Design principles, distilled

- **Never carry large content through a hook** — inject a signal, let the agent fetch.
- **A real `Read` is what unlocks `Write`** — and what truly orients the agent.
- **Lazy-load heavy procedures** via slash commands; keep always-on context (`CLAUDE.md`) thin.
- **Append for the record, rewrite-in-place for the view** — lossless growth and bounded
  leanness, each guaranteed by the operation, with no maintenance ritual.
- **Bound every cost by something that should be bounded** — invariants and relevant
  entries, never total history. Orientation reads the digest; appends read nothing; only
  selective, on-demand reads touch history.
- **Make compaction safe by making it non-destructive** — evict from the view freely
  because the immutable record always backs it.
- **Keep the why-not at all costs** — it's the one thing nothing else records.
