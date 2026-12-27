---
name: mra-track
description: Use when an OpenSpec change in an mra-flow orchestrator has validated artifacts and its tasks must be tracked in beads - phase 3 of the mra-flow workflow.
disable-model-invocation: true
argument-hint: <change-id>
---

# mra-track — phase 3: tasks.md → beads

Turn `openspec/changes/<change-id>/tasks.md` into a beads epic with one child issue per task. Conventions: `.mra-flow/docs/agents/issue-tracker.md`.

If `$ARGUMENTS` ends with `/c`, the `mra-clear` mod is not loaded: do nothing of what follows, tell the user to run `/clear`, then this command without `/c`.

## Steps

1. Preconditions: `openspec validate <change-id> --strict` passes. Stop and report if not.
2. **Idempotency.** `bd list -t epic -l openspec:<change-id> --all --json`. If an epic exists, list its children (`bd children <epic> --json`) and only create what is missing (an open `-t task` child without `estimated_minutes` gets its estimate, *Task estimates* below), matching tasks to children by their `task` metadata (`X.Y`), never by title; never duplicate. A child with metadata `dropped` was removed by `/mra-update`: never recreate it.
3. Create the epic. If the change id is a slice of a roadmap (`.mra-flow/docs/agents/roadmap.md`, *Finding the slice of a change*) and its slice epic exists, promote it instead, as *Promotion* in that file says, then set the row's Status to `in progress` and its Epic, and its start: `.mra-flow/bin/mra-effort record <initiative> <change-id> --start "<start>"`, with `<start>` from `.mra-flow/bin/mra-effort measure <change-id> --json` (its grill, usually; plus `--alias <grill topic>` when the grill did not name the change). Otherwise:
   ```bash
   bd create "<change-id>: <proposal title>" -t epic -l openspec:<change-id> \
     --spec-id openspec/changes/<change-id> -d "<proposal Why, 1-3 lines>" --silent
   ```
4. For each checkbox task `X.Y [<key>] <text>`, create a child (labels `openspec:*` are inherited). The title is short: `X.Y <summary>`, where the summary is the part of `<text>` before `; verify` (or its first clause), at most ~80 chars. The full text goes in the description:
   ```bash
   bd create "X.Y <summary>" -t task --parent <epic> -l repo:<key> \
     -d "<full text>" --acceptance "<verification stated in the task; Covers: lines>" \
     --metadata '{"task":"X.Y","weight":<weight>}' --estimate <minutes> --silent
   ```
   `<minutes>` comes from *Task estimates* below.
   The `task` metadata is the one link between a task and its issue: every other phase finds the issue of `X.Y` with `bd list --parent <epic> --metadata-field task=X.Y --all`.
   Always write it as a JSON string with `--metadata '{"task":"X.Y"}'` (on create and on update; it merges with the other keys). Never `--set-metadata task=X.Y`: bd parses that value, so `2.10` is stored as the number `2.1` and collides with task 2.1.
5. For each `Depends on: A.B` under task `X.Y`: `bd dep add <id of X.Y> <id of A.B>`.
6. Verify: `bd dep cycles` reports none; `bd ready --parent <epic>` shows only tasks without dependencies; the *Plan check* below reports no mismatch.
7. End with `bd show <epic>` output summary, the build budget and the task estimates (weight and minutes per task, their sum as `<HH>h <MM>m`, two digits each, never decimal hours), and the next command: `/mra-build <change-id> /c`.

## Task estimates

Shared with `/mra-build` and `/mra-update`, which point here by this heading: keep its name. Every planned task, and every bug filed into the epic, carries `--estimate <minutes>`: the effective minutes one developer with the agent needs to finish it in `/mra-build` (implementation, spec and quality review, fix rounds). `/mra-build` sums them into the hours left of its progress bar.

1. **Weight** each open task from its text: `1` one file or a small test, config or docs; `2` a few files in one repo, one endpoint or component with its tests; `4` a new screen, a contract change, a data migration, a cross-cutting refactor.
2. **Build budget** `B`, in minutes:
   - the change is a slice of a roadmap (`.mra-flow/docs/agents/roadmap.md`) with a *Revised (h)* range (else its *Estimate (h)*): its upper bound × 60 × the **build share**, the `mra-build` hours over the total actual hours of the done slices in *Actuals by phase*; `0.5` while no slice is done;
   - otherwise: `30 × Σ weights`.
3. **Unit** `u = B / Σ weights`; each task gets `round(u × weight)` minutes, to the nearest 5, at least 10, and its weight in metadata (`"weight":<weight>`, merged with `task`). On a re-run (a task added by `/mra-update`, an epic tracked before task estimates), tasks already estimated keep theirs and the unit is not recomputed from `B`: `u` = the sum of their estimates over the sum of their recorded weights (their mean estimate when no weight is recorded), and only the missing tasks are sized with it, so added work adds hours instead of splitting what is left.
4. A bug filed into the epic during the build or a fix gets `round(u × weight)` too, weighted from its finding (`u` = the mean estimate of the epic's tasks). A child without `estimated_minutes` counts as `u`.

Write it on create (`--estimate`) or later with `bd update <id> --estimate <minutes> --metadata '{"weight":<weight>}'`. Never change the estimate of a closed child. A task removed by `/mra-update` is closed with metadata `dropped`: it leaves the counts and the hours left.

## Plan check

Shared with `/mra-update`, `/mra-verify` and `/mra-archive`, which point here by this heading: keep its name. Read-only: it reports, it changes nothing.

`tasks.md` owns the plan (what to do), beads owns the status. The check compares the checkbox tasks of `tasks.md` with the epic's planned children: `bd list --parent <epic> -t task --has-metadata-key task --all --json`, leaving out the children with metadata `dropped`.

Legacy epics, tracked before the `task` metadata existed, keep the link in a `tasks.md map: 1.1=<id>, ...` line of the epic notes (the last one wins). Before the first check on such an epic, copy it into metadata (`bd update <id> --metadata '{"task":"X.Y"}'`) and say so in the report.

Report one line per mismatch:

| Mismatch | Usual cause |
|---|---|
| a task `X.Y` with no child | task added to `tasks.md` by hand, outside `/mra-update` |
| a child whose `X.Y` is not in `tasks.md` | task removed or renumbered by hand |
| two children with the same `X.Y` | duplicate tracking |
| child description or acceptance differs from the task text, its verification or its `Covers:` lines | task rewritten by hand |
| child `repo:<key>` differs from the task's `[<key>]` | task moved to another repo by hand |
| child dependencies differ from the task's `Depends on:` | dependencies changed by hand |
| a `-t task` child of the epic with no `task` metadata | planned work tracked outside `tasks.md` |
| a child whose `task` metadata is a number, not a string (`2.1` where the title says `2.10`) | written with `--set-metadata task=X.Y`, which parses the value |
| a ticked checkbox before `/mra-archive` | status written into the plan |

Bugs (`-t bug`) are never part of the check: they live only in beads. Every mismatch is fixed by `/mra-update <change-id>`, never by editing the issue or `tasks.md` alone.

## Rules

- Show the model at work: `Model: <model> (<role>)` at the phase start, with every subagent dispatch and whenever it changes; see `.mra-flow/docs/agents/model-display.md`.
- **Roadmap impact.** Work found here that deserves its own slice, a change grown past its range, a new dependency or a slice made unnecessary: record it on the epic and recommend `/mra-roadmap` with its ready prompt in the close summary, as *Roadmap impact* in `.mra-flow/docs/agents/roadmap.md` says. Never build that work here, never create its epic, never block the phase.
- `tasks.md` checkboxes stay unticked; beads holds live status.
- Task numbers are stable once tracked: never renumber a task, never reuse the number of a removed one.
- A task missing its `[<key>]` tag, or naming a key not declared in `mra-flow.toml`: stop and ask, do not guess the repo.
