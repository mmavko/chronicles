# chronicles

A Claude Code plugin that gives a project persistent memory across sessions, written and
used by the agent itself. A `.chronicles/` folder holds immutable decision entries and one
small digest. A SessionStart hook says the memory exists, the model-invoked `record` skill
writes entries when a decision lands, and a stdlib Python checker keeps the digest honest.

The design and its rulings are `docs/design-v2.md` (where it and `template/README.md` differ, the template is current); why it is shaped this way is `docs/rationale.md`.

## Install

```
claude plugin marketplace add mmavko/chronicles
claude plugin install chronicles@chronicles --scope project
```

Then ask the agent to set up chronicles in the project (new project) or to adopt it (a
project with v1 chronicles). The `init` skill does it.

## Layout

```
.claude-plugin/       plugin.json, marketplace.json
skills/record/        when a decision lands: read .chronicles/README.md, write the entry
skills/init/          bootstrap, adopt (from v1) and upgrade
hooks/hooks.json      SessionStart -> scripts/signal.sh (a signal, never content)
scripts/chronicles-check   the checker: E1-E6 errors, W1-W6 warnings, --signal/--list/--who/--metrics
scripts/signal.sh     bounded start-up signal; silent without .chronicles/
template/             README.md (the procedure), digest.md, config: what init copies into a project
docs/                 rationale.md; history/ holds the v1 single-file approach
tests/                python3 -m unittest discover tests
```

## Test

```
python3 -m unittest discover tests
```
