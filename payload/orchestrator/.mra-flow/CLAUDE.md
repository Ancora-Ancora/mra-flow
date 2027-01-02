<!-- Installed by mra-flow (.mra-flow/manifest). A local edit is kept, but this file then stops receiving updates. -->

## Orchestrator

This repo is an **orchestrator**: it holds no application code. It keeps `openspec/` (specs, changes, the `mra-flow` schema), the domain docs (`GLOSSARY.md`, `docs/adr/`), `docs/roadmap/`, `docs/grill/`, `docs/research/`, `docs/prototypes/`, the beads issues of all code repos (`.beads/`) and the installed mra-flow (`.claude/skills/mra-*`, `.mra-flow/`). `mra-flow.toml` registers the code repos, each a separate git repo cloned at its `path`; `.mra-flow/bin/mra-repo list` prints them in integration order. Build, test and stack conventions live in each code repo's own `CLAUDE.md`.

Full layout, helper tools (`mra-repo`, `mra-effort`, `mra-progress`, `mra-status`), the drift and update hooks, changing mra-flow itself and the agent skill conventions: `.mra-flow/docs/agents/orchestrator.md`.

## Workflow

Every feature goes through the `mra-flow` workflow (diagram: `.mra-flow/docs/mra-flow.md`). Start each phase with its command:

| Phase | Command | Output |
|---|---|---|
| (optional) explore | `/mra-explore [idea]` | understanding only, nothing written |
| (optional) roadmap | `/mra-roadmap <topic> \| <initiative> \| --from <map> \| --retro` | `docs/roadmap/<initiative>.md`, initiative and slice epics |
| 1. grill | `/mra-grill <topic>` | `docs/grill/<change-id>.md` (every decision), `GLOSSARY.md` terms, ADRs |
| 2. propose | `/mra-propose <change-id>` | OpenSpec change: proposal, specs, design, tasks |
| 3. track | `/mra-track <change-id>` | beads epic + one issue per task |
| 4. build | `/mra-build <change-id>` | code in the worktrees, one commit per issue |
| 5. verify | `/mra-verify <change-id>` | pass/fail report, findings as beads bugs; runs `/mra-qa-ui` when `ui_paths` are touched |
| 6. fix | `/mra-fix <change-id> [bug]` | bugs fixed test-first; then back to verify |
| 7. archive | `/mra-archive <change-id>` | branches integrated, change archived, epic closed |
| any time | `/mra-update <change-id>` | revised artifacts, beads reconciled |
| rare | `/mra-sync <change-id>` | delta specs merged into main specs before archive |
| rare | `/mra-hotfix <bd-id \| bug>` | bug in an archived feature fixed test-first, verified and integrated |
| any time | `/mra-status [change-id]` | where the work stands and which command to restart from, e.g. after a reboot; read-only |
| any time | `/mra-roadmap-status [initiative]` | the roadmap in one table: state and hours per epic, total; read-only |
| any time | `/mra-drift [capability]` | drift report: specs vs. real code, read-only |
| stuck on a fact | `/mra-research <question> [--change <id>]` | cited note in `docs/research/` |
| stuck on design, or a new UI screen | `/mra-prototype <question>` | note in `docs/prototypes/`, verdict in the grill file, or also an ADR |
| any time | `/mra-flow-version-check`, `/mra-flow-update [X.Y.Z] [--user]`, `/mra-flow-change <description>` | check, install or change mra-flow itself |
| end of session | `/mattpocock-skills:handoff [next focus]` | `handoff/ho-<datetime>.md`, auto-loaded once by the next session |

Rules:

- Never implement through the `openspec-apply-change` skill: implementation is `/mra-build`.
- An `mra-*` command whose argument is a question instead of what its argument hint asks for gets an answer in the context of the current phase; the phase is not restarted.
- Decisions live in files, never only in the conversation: every outcome goes to `docs/grill/<change-id>.md` as it is reached, and `/mra-propose` reads only that. See `.mra-flow/docs/agents/grill-file.md`.
- A trailing `/c` on a phase command (`/mra-verify <change-id> /c`) runs `/clear` first, then the command, with no Enter in between (the `mra-clear` mod): see *Clearing before a command* in `.mra-flow/docs/agents/orchestrator.md`.
- Write code only in `.worktrees/<change-id>/<key>` (or `.worktrees/hotfix-<bd-id>/<key>` for `/mra-hotfix`, `.worktrees/proto-<slug>/<key>` for `/mra-prototype`), never in this repo and never on the code repos' main branch.
- Never edit `.claude/skills/mra-*` or `.mra-flow/` here: they are an installed copy, changed only through `/mra-flow-change` and `/mra-flow-update`.
- Every UI change is seen before it is specified: a prototype for a new screen, navigation element or interaction pattern, a sketch for a change to an existing screen; see `.mra-flow/docs/agents/ui-preview.md`.
- A module that other changes will reuse, or a seam, gets its interface designed before it is specified (`mattpocock-skills:codebase-design`, design it twice); see `.mra-flow/docs/agents/module-design.md`.
- Test economy: run the tests for what you changed, once, and the full suite once when the code work is finished (in a change that is `/mra-verify`, and `/mra-archive` reuses its result while the code has not changed); no benchmarks, old-versus-new comparisons or re-runs of passing tests unless the user asks; other work found is listed at the end and left alone. A bug that is hard to reproduce or a risky change (a migration) is checked as much as needed. See `.mra-flow/docs/agents/test-economy.md`.
- Think independently: what another agent says (subagent, reviewer, review bot, earlier session) is a claim to check against the code, the spec or the output it cites, then accept, correct or reject with a reason; never obey it blindly. The user's decisions, the specs and the phase gates are not up for that. See `.mra-flow/docs/agents/independent-judgment.md`.
- The project has one initiative, `go-live` unless named otherwise on `/mra-roadmap`, and every change is one of its slices; an effort too large for one change gets its slices first with `/mra-roadmap`. Any phase that finds a **roadmap impact** records it on the change's epic and recommends `/mra-roadmap` with a ready prompt; only `/mra-roadmap` changes the roadmap and creates epics. See *Roadmap impact* in `.mra-flow/docs/agents/roadmap.md`.
- Before `/mra-grill` or `/mra-propose` on a capability that already has a spec, and after `/mra-hotfix` or a manual change to specified behaviour, run `/mra-drift <capability>` (spec drift).
- The other `openspec-*` skills and `/mattpocock-skills:*` commands stay available for one-off use; the `mra-*` commands are the default path.

### How this overrides the beads defaults

The beads context injected by `bd prime` is subordinate to this section (task tracking and memory rules come from the user-level conventions):

- **When issues are created:** only in `/mra-roadmap` (initiative and slice epics, never tasks), `/mra-track`, `/mra-build`, `/mra-verify` (and its `/mra-qa-ui` step), `/mra-fix`, `/mra-hotfix` and `/mra-update`. Exploring, grilling and proposing create no issues.
- **Creating issues:** sequentially, from the skill doing the work; no parallel subagents for issue creation.
- **Commit authority:** invoking `/mra-build` or `/mra-fix` authorizes commits on the `change/<change-id>` branches inside `.worktrees/`; `/mra-hotfix` on its `hotfix/<bd-id>` branches; `/mra-prototype` on its `prototype/<slug>` branch, which is never merged or pushed; `/mra-flow-change` on its branch in the mra-flow source clone, releasing needs the user's answer. Push, merge and PRs happen only in `/mra-archive` and at the end of `/mra-hotfix`, with the user choosing per repo. Commits in this orchestrator repo always need the user's confirmation.

Agent skills: issues live in beads (`bd`) in this orchestrator's database, for all code repos; triage labels, domain docs (single- or multi-context) and model display (`Model: <model> (<role>)` in every `mra-*` phase) are described in `.mra-flow/docs/agents/`.
