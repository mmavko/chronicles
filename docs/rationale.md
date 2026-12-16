# Why chronicles is built this way

For maintainers. The procedure agents follow is `template/README.md`; the v2 design and its
rulings are in `docs/design-v2.md`. This file keeps the reasoning that did not change between
versions: the facts about agents and the Claude Code harness that the design depends on.

## The model: an event log plus a view

Project memory is an **append-only event log plus a materialized view**. The two parts have
irreconcilable requirements: the log must be lossless and grow forever, and the view must
stay small and current. No single file gives both.

- **Entries** are events: dated, immutable, "we tried X, it failed because Y, so we chose
  Z". They hold the *why*, and above all the *why-not*. They are read on demand.
- **The digest** is state: undated current law, the open questions, the hazards that still
  bite, each with a pointer to the entry that holds the reasoning. It is rewritten in place
  and held under a word budget.

They are not a long and a short version of the same thing. They answer different questions
("what happened and why?" and "what is true now?"). A digest line never restates an entry; it
states the current rule and points.

Entries are immutable. A decision that replaces an earlier one is a new entry that names the
old one. Corrections are new events, not edits of history.

Immutability must not freeze the project around the chronicle. An entry's `changes:` names
files as they were when it was written, so the checker accepts a path that git history shows
once existed: the project stays free to move and delete files, and an entry is never edited to
follow them. The digest is live state, so its pointers must resolve in the current tree.

## Four facts the design rests on

### 1. A hook must not carry large content

When a hook prints a large payload, the harness truncates it to a small preview and saves
the rest to a file. If the hook injected memory directly, the agent would behave as if it
had the whole thing when it had a slice: silent context loss, the worst kind. So the hook
carries a **signal**, not content: presence plus bounded metadata. The agent fetches what it
needs.

### 2. Only a real `Read` unlocks `Write`

Edit and Write require a genuine prior `Read` of the file in the same session. Content that
arrives through a hook does not count. Injecting content is a dead end twice over: it cannot
satisfy the write prerequisite, and it can only fake having read. A signal forces a real
`Read`, which orients the agent and unlocks the later write.

### 3. Growth is the adversary, and it attacks at two moments

- **At orientation**, every session: one big file pulls the whole history into context.
- **At write time**: appending to one file means reading it first (fact 2), so each write
  costs more as the file grows.

Splitting into a digest and entries defeats both. Orientation reads only the digest, which
is bounded by the number of live rules and not by the project's age. Adding an entry is a
`Write` to a new path, so it reads no history however large the archive is.

v1 added an assumption that turned out false: that rewriting the digest in place would prune
it. It went from 33 to 500 lines in six weeks, because agents add lines and rarely remove
them. v2 replaces the assumption with a hard word budget and a mechanical check.

### 4. Reads should be random-access

When an agent does need history (is this settled? what replaced it?), one file forces an
all-or-nothing read. One file per entry makes reads precise: titles are greppable, the
digest points at the right entry, and `supersedes` says which entry is live.

## The curation policy: what earns a line, and where

A chronicle is a cache of reasoning, and a cache needs eviction. The key is **the cheapest
place a fact could otherwise live.**

1. **Record what is expensive to reconstruct, not what happened.** Git holds the what and
   the when. The chronicle holds the why and the why-not.
2. **Value decays as the artifact solidifies.** Once a decision is a passing test, a doc or
   a CLAUDE.md rule, its digest line has graduated. Drop it from the digest; the entry stays.
3. **Protect the rejected alternative above all.** "We chose X" is cheap to re-derive. "We
   chose X and rejected Y because Z" is what stops a future session from reopening a settled
   question.
4. **One source of truth.** The digest states and points; it never restates.
5. **Separate the durable from the dated.** Rules belong in the digest; events belong in
   entries.
6. **Resolved questions become tombstones.** An open item that gets answered leaves only its
   answer (a rule, with a pointer). The deliberation stays in the entry.

## Why compaction is safe

The digest can be cut as hard as the budget demands, because nothing is destroyed: the
entry behind any dropped line is immutable and permanent. This is eviction from the view,
not deletion from the record.
