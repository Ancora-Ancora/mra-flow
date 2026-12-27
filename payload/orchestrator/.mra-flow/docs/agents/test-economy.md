# Test economy: how much to test, and what to leave alone

Rule shared by `/mra-build`, `/mra-verify`, `/mra-qa-ui`, `/mra-fix`, `/mra-hotfix` and `/mra-archive`. It overrides the superpowers and `mattpocock-skills` steps that ask for more runs.

## The rule

1. **Run the tests for what you changed, once.** The red run and the green run of a test-first change are its two runs, and both are mandatory; a refactor after green changes the code, so it gets one more targeted run. After a failure, run again only what failed or what the correction touched.
2. **Run the full suite once, at the end.** The end is `/mra-verify` step 2 (`/mra-hotfix` step 6), once per touched repo, never per task, per commit or per bug; `/mra-archive` reuses that result while the code has not changed. Outside the `mra-*` phases, it is when the code work is finished, before saying it is done.
3. **No benchmarks, no old-versus-new comparisons, no re-run of passing tests**, unless the user asks.
4. **Do what was asked.** Other work worth doing is listed at the end and left alone.

## The exception

Check as much as needed, full suite, repeated runs and before/after comparisons included, for:

- a bug that is hard to reproduce, or a performance bug;
- a risky change, like a migration or another change that is hard to undo.

Say in one line which case applies and what the extra checks are.

## What it replaces

| Where | Instead of | Do |
|---|---|---|
| `using-git-worktrees`, *Verify Clean Baseline* | the full suite on a fresh worktree | no test run. If a test outside the change fails later, run that one test on the base commit to see whether it already failed |
| `subagent-driven-development`, implementer prompt | the full suite before each commit | the tests of the files the task touches, and of their direct callers |
| `test-driven-development`, *"Other tests" means the project's suite* | the full suite before calling a change done | the same targeted tests; report that the full suite was not run |
| final reviews and their fixes | the suite after each fix round | the tests that cover the fix |
| `verification-before-completion` | a fresh run before every claim | a run counts as evidence while the code it ran on has not changed; name its command and result |
| `finishing-a-development-branch`, step 1 | the suite before integrating | no run when the branch is still at the commit `/mra-verify` recorded and the worktree is clean |
| `finishing-a-development-branch`, merged result | the suite after every local merge | one run only if the default branch had moved, so the merged tree is not the verified one |

## The brief for subagents

Subagents do not see this file. Paste this into every implementer, fix and reviewer prompt, and leave out any template line that asks for the full suite:

> Run the tests for what you changed, once; do not run the full suite, it runs once at the end of the change. In test-first work the red run and the green run are two separate runs: do both, plus one after a refactor. Do not benchmark, compare old and new, or re-run passing tests. Do only this task: list other work worth doing at the end of your report and leave it alone.

When the exception applies, replace the limits on runs with the checks the task needs.

## Other work found on the way

- It breaks a spec scenario of this change, or this change caused it: a bug of the epic, as each skill says.
- Anything else: an issue outside the epic (`-l repo:<key>,needs-triage --deps discovered-from:<id>`), not worked on, and listed in the phase's closing message. An effort of its own is a roadmap impact (`.mra-flow/docs/agents/roadmap.md`).
