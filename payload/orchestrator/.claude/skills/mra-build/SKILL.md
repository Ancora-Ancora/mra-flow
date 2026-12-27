---
name: mra-build
description: Use when an OpenSpec change in an mra-flow orchestrator is tracked in beads and ready to implement in its code repos - phase 4 of the mra-flow workflow. Replaces the openspec-apply-change skill.
disable-model-invocation: true
argument-hint: <change-id>
---

# mra-build — phase 4: implement with superpowers

Implement the change's beads tasks in the code repos with the superpowers suite. The orchestrator holds no code: all code goes to the worktrees below.

If `$ARGUMENTS` ends with `/c`, the `mra-clear` mod is not loaded: do nothing of what follows, tell the user to run `/clear`, then this command without `/c`.

## Layout

The code repos are declared in `mra-flow.toml`; `.mra-flow/bin/mra-repo list` prints `<key> <path> <depends_on>` for each.

| Item | Value |
|---|---|
| Worktree | `.worktrees/<change-id>/<key>` |
| Branch | `change/<change-id>`, from the code repo's default branch |

Only create worktrees for repos that have tasks (a `repo:<key>` label on an open child of the epic).

## Steps

1. Preconditions: the epic for `openspec:<change-id>` exists and has open children. Otherwise stop and suggest `/mra-track <change-id>`. An open `-t task` child without `estimated_minutes` (an epic tracked before task estimates) → size the missing ones first, as *Task estimates* of `/mra-track` says, and show them.
2. **Toolchain preflight.** For each repo with tasks, run the `--version` of every tool its build/test commands use (its `CLAUDE.md`; without one, its `README`/`DEV.md`, build files and `bd memories <key>`), e.g. `uv`, `pnpm`, `node`. If a task needs a browser (e2e, page check), check the browser tool the repo's tests use actually launches (look for setup notes with `bd memories <tool>`). If the change touches a repo's `ui_paths` (`.mra-flow/bin/mra-repo ui-paths <key>`), check now what `/mra-qa-ui` will need (its step 4: `node`, Playwright, the interactive browser tool of `bd memories qa-ui`), so verify does not stop on it. Stop and report what is missing, with the install command; do not start with a broken toolchain.
3. **Worktrees.** Call the Skill tool with `superpowers:using-git-worktrees`, and apply it per repo with the layout above (`git -C <path> worktree add <orchestrator>/.worktrees/<change-id>/<key> -b change/<change-id>`). If a repo has no commits yet (`git -C <path> rev-parse HEAD` fails), stop and ask the user to create an initial commit there first. Reuse existing worktrees. Skip the skill's baseline test run.
4. **Plan.** Call the Skill tool with `superpowers:writing-plans`. Inputs: `proposal.md`, `specs/`, `design.md` (its `## Contract:` sections first), the relevant glossaries and ADRs (`.mra-flow/docs/agents/domain.md`), and `bd children <epic>`. Overrides:
   - Save to `openspec/changes/<change-id>/plan.md`, not `docs/superpowers/plans/`. It stays there and is archived with the change.
   - The plan header's `**Spec:**` field lists `openspec/changes/<change-id>/proposal.md`, `specs/` and `design.md`: the OpenSpec change is the binding authority.
   - One `### Task N: [<bd-id>] <title>` per beads issue: never add, merge or drop tasks. Order them so every task comes after the tasks it depends on (`bd dep list <child-id> <child-id> ...` for all children).
   - Each task states its worktree path (`.worktrees/<change-id>/<key>`) and its commit message: `<bd-id> <change-id>: <summary>`.
   - Test steps name the targeted test command of the task; no step runs the full suite.
   - Execution method is already chosen: subagent-driven. Ask the user only to review the plan.
5. **Execute.** Call the Skill tool with `superpowers:subagent-driven-development` for `plan.md`, with `superpowers:test-driven-development` for every task. The SDD ledger (`.superpowers/sdd/…/progress.md`) is SDD's recovery map; beads stays the source of truth. As controller, around each plan task:
   - **before dispatch:** check the issue is in `bd ready --parent <epic>` (its dependencies are closed); stop and report if it is not. Then `bd update <bd-id> --claim`.
   - **name the bd id in every dispatch prompt:** the implementer, reviewer, re-reviewer and fix prompts each state the task's bd id (`<bd-id>`), so `mra-effort breakdown` can attribute the subagent's hours and tokens to the task at archive.
   - **in the implementer brief:** the worktree path and the exact commit message above. The implementer commits; the controller does not commit.
   - **in every implementer, fix and reviewer prompt:** the *brief for subagents* of `.mra-flow/docs/agents/test-economy.md`, in place of the template's "run the full suite once before committing", and the *brief for subagents* of `.mra-flow/docs/agents/independent-judgment.md`.
   - **review packages:** SDD's `scripts/` resolve the git repo from the current directory. Run `sdd-workspace` from the orchestrator root (the workspace lives there, next to `plan.md`), but run `review-package` from inside the task's worktree, with the 4th argument `OUTFILE` set to `<workspace>/review-<base7>..<head7>.diff`.
   - **when the ledger records `Task N: complete`:** `bd close <bd-id> --reason "<summary>; commit <sha>"`, then `bd update <bd-id> --set-metadata models="<role>=<model>; ..."` with every model that worked on the task (implementer, reviewers, fix rounds; see *Record* in `.mra-flow/docs/agents/model-display.md`). After step 6, the same key on the epic for the final reviews.
   - **on resume after compaction:** for each `Task N: complete` in the ledger whose issue is still open, close it; never re-dispatch a completed task.
   - **integration task (end-to-end check):** the implementer writes the check as a script that reruns unattended against live servers, and commits it in the task's repo: in the repo's e2e suite when it has one, else as a standalone script (e.g. `e2e/<change-id>.<ext>`, with the setup it needs written at its top). Never only in a scratchpad or the SDD workspace, which die with the session. The close reason names the command that runs it; `/mra-verify` reruns that command.
   - **progress bar:** see *Progress bar* below; print it at every step listed there.
6. **Final review, per repo.** Where SDD runs its final whole-branch review, run one per touched worktree (branch `change/<change-id>` against the code repo's default branch), each on the session's model, or a more capable one only if the user asks. File each finding before fixing it, so the fix commit can cite a beads id:
   - a finding fixed in this change → `bd create "<finding>" -t bug --parent <epic> -l repo:<key> --estimate <minutes> -d "Found in the final review of <change-id>: <evidence>"` (no `--deps discovered-from:<epic>`: `--parent` already links the epic, and bd rejects a second dependency on it); commit message `<bug-id> <change-id>: <summary>`;
   - a finding parked as minor → `bd create "<finding>" -t task -l repo:<key>,needs-triage --deps discovered-from:<epic>`, outside the epic, so it does not block archive.
7. **Save the rulings.** Before SDD deletes its workspace, copy every `Ruling:` line of `<workspace>/progress.md` into the epic: `bd update <epic> --append-notes "SDD rulings: ..."`. The ledger dies with the workspace; the epic keeps the decisions.
8. **Stop.** After the final reviews, do NOT call `superpowers:finishing-a-development-branch`, even though SDD says to: integration happens in `/mra-archive`, after verify. Leave the worktrees and branches in place.
9. **Mid-build discoveries:**
   - a defect that breaks this change's specs, or that this change caused, outside the current task: `bd create "<bug>" -t bug --parent <epic> -l repo:<key> --estimate <minutes> --deps discovered-from:<current id>`, then continue;
   - any other defect or improvement: `bd create "<finding>" -t <bug|task> -l repo:<key>,needs-triage --deps discovered-from:<current id>`, outside the epic; leave it alone and list it at the end;
   - work that deserves its own slice (*Roadmap impact* in `.mra-flow/docs/agents/roadmap.md`: outside the proposal, or an effort of its own): record it on the epic, do not build it, continue; the same for a final-review finding of that size;
   - a **spec gap** (the spec or design is wrong, or silent on behaviour a task must decide): stop the task, tell the user, and run the `/mra-update <change-id>` steps (artifacts, then beads reconcile). Then update the stale `plan.md` tasks, print the progress block again (the added or removed tasks change its counts and hours left), and resume. Never settle a spec gap in code alone.
10. When every task issue of the epic is closed, say that the full suite has not run yet (`/mra-verify` runs it), list the other work found and left alone, and end with the `Roadmap impact:` lines recorded during the build, if any, with their `/mra-roadmap` prompt, and the next command: `/mra-verify <change-id> /c`.

## Progress bar

From plan approval (step 4) until the last task closes, every message the controller writes to the user starts with a three-line progress block, so the user always sees where the build stands, how many hours are left and which model is working. Never draw it by hand: print the output of

```bash
.mra-flow/bin/mra-progress <epic> --change <change-id> --session "<controller model>" \
  [--task <bd-id> --stage "<stage>" --pct <percentage>] [--model "<model> (<role>)"]
```

in a fenced code block, as it is:

```
Tasks done       [████▓░░ 3/15 ░░░░░░░] ~08h 00m left | mra-build <change-id>
Current Task 2.4 [███████ 65% █░░░░░░░] ~00h 25m left | spec review | [<bd-id>] <title>
Model            Sonnet 5.6 (reviewer) · session Opus 5.6
```

The script reads `bd children <epic> --json` at every call, so counts and hours left always follow beads: bugs filed in step 6, tasks added by `/mra-update` (estimated by it, *Task estimates* of `/mra-track`) and tasks it removed (metadata `dropped`, left out). What it prints:

- **Line 1:** closed/total children of the epic, one `▓` cell for the task in flight, then the hours left of every child not closed and `| mra-build <change-id>`.
- **Line 2:** `Current Task <X.Y>` (the issue's `task` metadata; `Current Bug` for a bug), its bar with the percentage, its hours left, the stage and `| [<bd-id>] <title>`; without `--task`, the idle line.
- **Hours left:** `~<HH>h <MM>m left`, two digits each, rounded to 5 minutes, never decimal hours: from `estimated_minutes`, the task in flight counted for `estimate × (1 − percentage / 100)`, a child without an estimate counted as the mean of the others, never below `~00h 00m`; `~--h --m` when there is nothing to sum.
- **Line 3:** `Model`, then the subagent's model and role (`implementer`, `reviewer`, `fix round <n>`, `final review <key>`; `(<role>, inherited)` when dispatched without an explicit model) and ` · session <model>`; only `session <model>` with no subagent in flight. This is the build's form of the model line of `.mra-flow/docs/agents/model-display.md`.

What the controller passes:

- **Stage:** `claimed` → `implementing` → `spec review` → `quality review` → `fixing review` → `closed`; during step 6 `final review <key>` (or the fix being worked on); `paused: spec gap` while `/mra-update` runs; nothing in flight → no `--task` (idle), or the task just closed with `--stage closed --pct 100`.
- **Percentage:** the controller cannot see inside a running subagent, so it is an estimate from the stage: `claimed` ~5%, `implementing` 10-50%, `spec review` / `quality review` 60-80%, `fixing review` ~85%, `closed` 100%. Refine it as reports arrive (a fix round lowers it back into the review range); the script caps it at 99% until `bd close`.
- **When:** after plan approval, before each dispatch, after each implementer or reviewer report, after each `bd close`, after every `/mra-update` that changed the epic's children, and on resume after compaction. Not through a todo list: beads stays the source of truth.
- **Every visible message, no exceptions:** the steps above are when the block changes, not the only times it is printed. Any text the user sees between plan approval and the last `bd close` opens with the block, including:
  - a one-line wait notice ("waiting for the implementer", "the reviewer is still running");
  - an answer to a side question the user asks while a subagent runs (the answer follows the block; the build does not pause);
  - the end-of-turn text, when the turn ends while a subagent runs in the background or the controller waits for the user.
  When nothing changed since the last print, run the script again with the same arguments: never reuse an older block, never skip it because the message is short.

## Rules

- **Independent judgment.** Implementer reports and reviewer findings are claims: check them against the diff and the spec, then accept, correct or reject each with a reason. See `.mra-flow/docs/agents/independent-judgment.md`.
- **Test economy.** Each task runs its own tests, once; the full suite does not run in this phase. See `.mra-flow/docs/agents/test-economy.md`, which overrides the superpowers skills on this.
- Show the model at work: `Model: <model> (<role>)` at the phase start, with every subagent dispatch and whenever it changes; see `.mra-flow/docs/agents/model-display.md`.
- **Roadmap impact.** Work found here that deserves its own slice, a change grown past its range, a new dependency or a slice made unnecessary: record it on the epic and recommend `/mra-roadmap` with its ready prompt in the close summary, as *Roadmap impact* in `.mra-flow/docs/agents/roadmap.md` says. Never build that work here, never create its epic, never block the phase.
- Beads is the source of truth for task status; session todo lists are scratch only.
- Do not tick `tasks.md`, and do not run the `openspec-apply-change` skill.
- Do not merge, push, or open PRs here, and do not run `finishing-a-development-branch`; that is `/mra-archive`.
