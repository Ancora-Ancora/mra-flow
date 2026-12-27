---
name: mra-verify
description: Use when all beads tasks of an OpenSpec change in an mra-flow orchestrator are closed and the work must be checked against its specs - phase 5 of the mra-flow workflow.
disable-model-invocation: true
argument-hint: <change-id>
---

# mra-verify — phase 5: verify against specs

Prove the change does what its specs say, in each touched repo and across the contracts between them. Every problem found becomes a beads bug; this phase fixes nothing.

If `$ARGUMENTS` ends with `/c`, the `mra-clear` mod is not loaded: do nothing of what follows, tell the user to run `/clear`, then this command without `/c`.

## Steps

1. Call the Skill tool with `superpowers:verification-before-completion`: evidence before claims, for every check below. A run of this phase is evidence for every later step that needs it: do not repeat it.
2. **Per repo worktree** (`.worktrees/<change-id>/<key>`): run the full test suite, linter and build, once; record the exact commands, the results and the commit (`git rev-parse --short HEAD`). Leave the e2e suite to step 5 when `/mra-qa-ui` runs it. A repo still at the commit of its last green run in the epic's `verify` notes is not run again: cite that note.
3. **Spec coverage.** For every `#### Scenario:` in `openspec/changes/<change-id>/specs/`, find the test that proves it (via `tasks.md` `Covers:` lines, then the code) and read its result in the run of step 2. A scenario with no passing test is a finding.
4. **Contracts.** For each `## Contract: <repo> -> <dependency>` in `design.md`, check both sides against it (paths, payloads, status codes, error shapes), and run the integration task's end-to-end check against live servers: the committed script whose command the integration task's close reason names (`bd list --parent <epic> --metadata-field task=X.Y --all`). A check with no committed script is a finding (file it); still run the check, with a throwaway script outside the code repos. Unit tests with a mocked client do not count as this check.
5. **UI.** Run the steps of `.claude/skills/mra-qa-ui/SKILL.md` (it cannot be called through the Skill tool) for `<change-id>`: project e2e suite, smoke runner, interactive browsing only where the smoke fails. It files its own findings (label `qa-ui`) and returns `qa-ui: PASS | FAIL | SKIPPED (<reason>)` for the report and the note of step 9.
6. **Code review.** Per worktree, call the Skill tool with `mattpocock-skills:code-review`, fixed point = the branch base (`git -C <path> merge-base change/<change-id> "$(git -C <path> branch --show-current)"`, where `<path>` is the code repo's main clone, which stays on its default branch), spec = the change's `proposal.md`, `specs/`, `design.md`. Tell the reviewers to exclude lockfiles (e.g. `uv.lock`, `pnpm-lock.yaml`, `package-lock.json`) from the diff.
7. `openspec validate <change-id> --strict`.
   **Plan check.** Run the *Plan check* of `/mra-track` (`tasks.md` against the epic's task issues). Each mismatch is a finding labelled `plan-drift` (see step 8).
8. **File findings.** A finding this change did not cause and its specs do not need goes outside the epic (`-l repo:<key>,needs-triage --deps discovered-from:<epic>`, no `--parent`) and is listed in the report. For each other real finding (after applying `superpowers:receiving-code-review` judgement):
   ```bash
   bd create "<finding>" -t bug --parent <epic> -l repo:<key>,verify \
     -d "<evidence: command, output, file:line>"
   ```
   Do not add `--deps discovered-from:<epic>`: `--parent` already links the epic, and bd rejects a second dependency on the same issue.
   A Plan check mismatch is filed with the label `plan-drift` instead of `repo:<key>` (add `repo:<key>` only when the task names one): `-l plan-drift,verify`.
9. Record the outcome: `bd update <epic> --append-notes "verify <date>: PASS|FAIL, <n> bugs, qa-ui: <result>, <key>@<commit> suite green|red, ..., <commands run>"` and `bd update <epic> --set-metadata models="<existing value>; verify=<model>; qa-ui=<model>"` (append to what build recorded; see *Record* in `.mra-flow/docs/agents/model-display.md`).
10. End with a pass/fail table per check; then the `Roadmap impact:` lines, if a finding is work of its own rather than a bug of this change (record each on the epic, *Roadmap impact* in `.mra-flow/docs/agents/roadmap.md`), with their `/mra-roadmap` prompt; then the next command: `/mra-update <change-id>` if `plan-drift` bugs are open (reconcile the plan before fixing code), else `/mra-fix <change-id> /c` if bugs are open, else `/mra-archive <change-id> /c`.

## Rules

- **Independent judgment.** Reviewer findings and the build's close reasons are claims: file a finding only after checking the lines it cites, and list the rejected ones in the report with the reason. See `.mra-flow/docs/agents/independent-judgment.md`.
- **Test economy.** This is the end of the change, where the full suite runs: once per repo. See `.mra-flow/docs/agents/test-economy.md`, which overrides the superpowers skills on this.
- Show the model at work: `Model: <model> (<role>)` at the phase start, with every subagent dispatch and whenever it changes; see `.mra-flow/docs/agents/model-display.md`.
- **Roadmap impact.** Work found here that deserves its own slice, a change grown past its range, a new dependency or a slice made unnecessary: record it on the epic and recommend `/mra-roadmap` with its ready prompt in the close summary, as *Roadmap impact* in `.mra-flow/docs/agents/roadmap.md` says. Never build that work here, never create its epic, never block the phase.
- Do not fix anything here; report and file.
- "Should pass" is not evidence: run it, or cite the run already made on the same commit.
