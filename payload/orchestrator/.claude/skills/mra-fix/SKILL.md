---
name: mra-fix
description: Use when an OpenSpec change in an mra-flow orchestrator has open beads bugs, or the user reports a defect in it - phase 6 of the mra-flow workflow.
disable-model-invocation: true
argument-hint: <change-id> [bug description]
---

# mra-fix — phase 6: fix bugs

Fix the change's open bugs one at a time, root cause first, test first.

If `$ARGUMENTS` ends with `/c`, the `mra-clear` mod is not loaded: do nothing of what follows, tell the user to run `/clear`, then this command without `/c`.

## Steps

1. If `$ARGUMENTS` includes a bug description, file it first: `bd create "<bug>" -t bug --parent <epic> -l repo:<key> -d "<repro>"` (ask which repo if unclear).
2. List work: `bd ready --parent <epic> -t bug`, leaving out bugs labelled `plan-drift`: those are not fixed in code but by `/mra-update <change-id>`, which closes them; if any is open, say so. Empty → go to step 5.
3. For each bug, in priority order:
   - `bd update <id> --claim`
   - **Diagnose** in the bug's worktree `.worktrees/<change-id>/<key>`, with the skill chosen by the table below. Find the root cause before any fix; record it with `bd update <id> --append-notes "debug skill: <name>; root cause: ..."`.
   - **Fix:** call the Skill tool with `superpowers:test-driven-development`. If diagnosis already produced a failing test that reproduces the bug, that test is the RED step: reuse it, do not write a second one. Otherwise write it first. For a `qa-ui` bug, write the RED test at the lowest level that reproduces it: a component/unit test first, an e2e test only when the defect needs the full app. Then the minimal fix, then green: that test and the ones covering the touched code, not the full suite.
   - Commit citing `<id>` and `<change-id>`; `bd close <id> --reason "<root cause + fix, commit sha>"`, then `bd update <id> --set-metadata models="<role>=<model>; ..."` (see *Record* in `.mra-flow/docs/agents/model-display.md`).
   - A new defect discovered on the way: file it with `--deps discovered-from:<id>`, do not fold it in; one this change did not cause goes outside the epic (`needs-triage`) and is listed at the end. A bug whose fix turns out to be an effort of its own (a redesign, another capability, a contract change) is a roadmap impact: record it as *Roadmap impact* in `.mra-flow/docs/agents/roadmap.md` says instead of fixing it here.
4. Repeat step 2 until no bug is ready.
5. End with the `Roadmap impact:` lines, if any, with their `/mra-roadmap` prompt, and the next command: `/mra-verify <change-id> /c` (always re-verify after fixes).

## Choosing the diagnosis skill

Shared with `/mra-hotfix`, which points here by this heading: keep its name.

Call the Skill tool with `mattpocock-skills:diagnosing-bugs` if **any** of these is true; otherwise call it with `superpowers:systematic-debugging`:

| Condition | Why diagnosing-bugs |
|---|---|
| The bug is about slowness or performance | needs a measured feedback loop |
| The bug is intermittent (does not happen on every run) | needs a raised reproduction rate |
| A failing test cannot be written from the bug description on the first attempt | needs its repro-building techniques |
| It is a regression (worked before, a known commit or version) | needs a bisection harness |
| It spans a contract between two code repos and needs an end-to-end repro | needs curl / headless-browser loops |
| It is labelled `qa-ui` and the smoke summary or screenshot does not point at the cause | needs a headless-browser repro loop |

**Switch mid-way:** if `systematic-debugging` has rejected 3 hypotheses without finding the root cause, stop it and call `mattpocock-skills:diagnosing-bugs`, carrying over what was ruled out. Record the switch in the bug notes.

## Rules

- **Independent judgment.** A bug's description, suggested cause and suggested fix are claims, whoever filed it: confirm them before fixing. Not a real defect → tell the user and close it with the evidence. See `.mra-flow/docs/agents/independent-judgment.md`.
- **Test economy.** Each fix runs its own tests, once; the full suite runs once in the `/mra-verify` that follows. A bug that is hard to reproduce gets as many checks as it needs. See `.mra-flow/docs/agents/test-economy.md`, which overrides the superpowers skills on this.
- Show the model at work: `Model: <model> (<role>)` at the phase start, with every subagent dispatch and whenever it changes; see `.mra-flow/docs/agents/model-display.md`.
- **Roadmap impact.** Work found here that deserves its own slice, a change grown past its range, a new dependency or a slice made unnecessary: record it on the epic and recommend `/mra-roadmap` with its ready prompt in the close summary, as *Roadmap impact* in `.mra-flow/docs/agents/roadmap.md` says. Never build that work here, never create its epic, never block the phase.
- No fix without a reproducing test.
- If a bug shows a spec or design is wrong, stop and tell the user: the artifacts change first (`/mra-update <change-id>`), then the code.
