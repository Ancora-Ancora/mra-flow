---
name: mra-status
description: Use at any time in an mra-flow orchestrator, above all after an interruption (a restart, a closed session), to see where the work stands and which command to restart from - read-only.
disable-model-invocation: true
argument-hint: [change-id]
---

# mra-status — where the work stands, where to restart

Tell the user what is in flight and which command resumes it. Read-only: change no file, no beads issue, no branch, and do not start the command you suggest.

## Steps

1. Run `.mra-flow/bin/mra-status [<change-id>]` (the id only when `$ARGUMENTS` gives one). It reads beads, `docs/grill/`, `openspec/changes/`, the worktrees, the newest handoff and the last `mra-*` commands of the session logs: beads alone does not know a change before `/mra-track`, nor uncommitted work. It fails → show the error, stop.
2. Look closer only where its output leaves the restart point unclear:
   - **uncommitted files in a worktree** → `git -C <worktree> status --short` and `git -C <worktree> diff --stat`: say which task they belong to. Never discard, stash or commit them.
   - **an interrupted issue whose commit already exists** → the work may be finished but not reviewed or closed: say so.
   - **a handoff newer than the last command**, or one about the change to resume → read its **State** and **Next steps**; when it disagrees with beads or git, they win: say what differs.
   - **the last command is not the suggested one** (e.g. `/mra-verify` typed, `/mra-build` suggested) → say why, from the facts printed.
3. Report, short, in this order:
   - **Restart from:** the command in a code block, and why in one line. With `/c` at its end only when this conversation holds other work and the command takes it (*Clearing before a command* in `.mra-flow/docs/agents/orchestrator.md`).
   - **State of the change:** phase, tasks closed out of the total, open bugs, the task interrupted, uncommitted work.
   - **Also open**, only when there is something: other changes, hotfix or prototype worktrees, left-over worktrees, uncommitted files of the orchestrator, the next roadmap slice.
   The interrupted conversation itself can be reopened with `claude --resume <session>` (the session id is in the output): mention it when work was cut in the middle of a task.

## Rules

- State only what the script, beads, git or a file shows; what cannot be known (e.g. how far an interrupted subagent got) is said to be unknown.
- Show the model at work: `Model: <model> (<role>)` at the phase start, with every subagent dispatch and whenever it changes; see `.mra-flow/docs/agents/model-display.md`.
- Hours of work done after this command still count for the phase in progress: `mra-effort` ignores `/mra-status`.
- Report in the user's language.
