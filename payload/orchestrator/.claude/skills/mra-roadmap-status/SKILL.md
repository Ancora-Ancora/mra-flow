---
name: mra-roadmap-status
description: Use at any time in an mra-flow orchestrator to see the roadmap as one table - every epic with its state, the hours spent or estimated, and the total - read-only.
disable-model-invocation: true
argument-hint: [initiative]
---

# mra-roadmap-status — the roadmap in one table

Show the project's roadmap, one row per epic. Read-only: no file and no beads issue changes; `/mra-roadmap` is the command that revises it.

## Steps

1. Run `.mra-flow/bin/mra-effort overview [<initiative>]` (the name only when `$ARGUMENTS` gives one). No roadmap → say so, suggest `/mra-roadmap`, stop.
2. Print its output as it is, as Markdown and not in a code block: every row, no figure recomputed or rounded, only the headings and the sentences below the table translated into the user's language.

The table:

| Column | Content |
|---|---|
| Epic | the slice's number, change id and beads epic |
| State | ✅ done · 🔄 in progress (being grilled and proposed included) · 🟡 to do |
| Hours | done: the hours spent; in progress: the hours spent so far, with the estimate; to do: the estimate, as a range |

The last rows are the totals of the *Hours* column: done, in progress, to do, in progress and to do together, and overall (hours spent on the done and in-progress epics plus the estimate of those to do). What is still estimated on the epics in progress is in none of them: the line below the table gives it, with the work left in all.

## Rules

- Show the model at work: `Model: <model> (<role>)` at the phase start, with every subagent dispatch and whenever it changes; see `.mra-flow/docs/agents/model-display.md`.
- All hours are effective hours (`.mra-flow/docs/agents/roadmap.md`); those of the epics in progress are measured now from the session logs of this machine, so work done on another machine is missing from them.
- Report in the user's language.
