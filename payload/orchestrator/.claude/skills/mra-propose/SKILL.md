---
name: mra-propose
description: Use when a grilled idea is ready to become an OpenSpec change in an mra-flow orchestrator - phase 2 of the mra-flow workflow.
disable-model-invocation: true
argument-hint: <change-id or short description>
---

# mra-propose — phase 2: OpenSpec change and artifacts

Create the OpenSpec change for `$ARGUMENTS` with all artifacts of the `mra-flow` schema (proposal, specs, design, tasks).

If `$ARGUMENTS` ends with `/c`, the `mra-clear` mod is not loaded: do nothing of what follows, tell the user to run `/clear`, then this command without `/c`.

## Steps

1. **Preflight.**
   - **Repos registered?** `.mra-flow/bin/mra-repo list`; if it prints nothing, recommend `.mra-flow/bin/mra-repo add <key> <remote> --description "..."` before proceeding: `tasks.md`'s `[<key>]` tags need at least one declared repo. Proceed if the user declines.
   - **Grill file.** Read `docs/grill/<change-id>.md` (`.mra-flow/docs/agents/grill-file.md`) and every document it names. It is the only source of decisions, never the conversation: a decision that only the conversation holds is shown to the user and, once confirmed, written to the file first.
     - Missing → stop: say that no decision of this change is recorded, and recommend `/mra-grill <change-id> /c`. Do not rebuild it from the conversation. Only if the user then answers that there is nothing to grill, create it with that answer as `D1` and go on.
     - `Status: open`, or entries under *Open points* → list them and ask the user: settle them now (written to the file as they are answered), go back to `/mra-grill <change-id> /c`, or leave them as open questions of `design.md`.
   - **UI preview check.** If the grill file or the topic brings a screen in a repo's `ui_paths` that `.mra-flow/docs/agents/ui-preview.md` says needs a preview, and that screen has no `preview:` line yet, recommend it now (`/mra-prototype <question>`, or a sketch in a question with a `preview`). Proceed if the user declines, recording `preview: declined (<reason>)`; the outcome goes to the grill file's *UI*.
   - **Module design.** If the change brings a module that other changes or slices will reuse, or places a seam (`.mra-flow/docs/agents/module-design.md`; a roadmap slice may carry the open point `module design: <module>`), run it now, before step 2: call the Skill tool with `mattpocock-skills:codebase-design` and follow its `DESIGN-IT-TWICE.md` on that module's interface. Carry the chosen interface, the rejected alternatives and the seam into step 2. Proceed if the user declines, recording `module design: declined (<reason>)`.
   - **Spec drift check.** Check whether `$ARGUMENTS` matches a capability already in `openspec list --specs`. If so, recommend `/mra-drift <capability>` before proceeding and resolving any DRIFT-SPEC it finds first: the proposal must build on the code's real current behaviour, not a possibly stale spec. Proceed if the user declines.
2. Call the Skill tool with `openspec-propose`, passing the change id/description, the path of the grill file with the decisions, facts, rejected alternatives and UI entries it holds, the `preview:` lines with their `docs/prototypes/` notes, and the module design from step 1, for `design.md`'s `## Module design` section. Follow it up to its closing prompt; the schema instructions carry the project rules (ADR citations, `## Contract:` sections, `[<key>]` tasks with `Depends on:` / `Covers:`).
3. **Check the result:**
   - `openspec validate <change-id> --strict` passes.
   - For every repo the proposal Impact names together with one of its `depends_on` (`.mra-flow/bin/mra-repo list`), `design.md` has a filled `## Contract: <repo> -> <dependency>`.
   - Every task in `tasks.md` has a `[<key>]` tag naming a repo declared in `mra-flow.toml`.
   - Every spec scenario appears in at least one task's `Covers:` line.
   - Every screen in `design.md`'s `## UI` that is new or changed has a `preview:` line (`.mra-flow/docs/agents/ui-preview.md`).
   - A module designed in step 1 has its `### <module>` in `design.md`'s `## Module design` (interface, seam, rejected, callers), or the section holds its `module design: declined (<reason>)` line.
   - **Every decision has landed.** For each entry of the grill file, find the artifact text that carries it and write its *Placement* line. A `D` found in no artifact, or contradicted by one, is a gap: fold it in, or ask the user before leaving it out and record their reason (`left out: <reason>`). Never leave one out silently.
   Fix any gap via the `openspec-update-change` skill (Skill tool) before going on.
4. **Roadmap.** If the change id is a slice of a roadmap (`.mra-flow/docs/agents/roadmap.md`, *Finding the slice of a change*), estimate the change again from `tasks.md` (tasks per repo, contract sections, screens in `## UI`, open questions), with the roadmap's size scale and its done slices as reference. Write the range in hours into the row's *Revised (h)*, set its Status to `proposed`, set the slice epic's estimate to the new upper bound (`bd update <slice epic> --estimate <hours × 60>`), and run `.mra-flow/bin/mra-effort report <initiative>` (totals and effort file). If the revised range falls outside the original one, add a Log line with the reason and tell the user; if it reaches XL, recommend splitting the change (`/mra-roadmap <initiative>`) before tracking it. Either is a `larger` roadmap impact, and work the proposal leaves out but means to do is a `new slice`: record them as *Roadmap impact* in that file says.
   If the change is a slice of no roadmap: when the project's roadmap exists, every change belongs to it (*One initiative per project* in that file), so recommend `/mra-roadmap <initiative>` to add it as a slice; otherwise check the late signals of *A roadmap found missing late* and, when one holds, recommend `/mra-roadmap --retro` once, as that section says. Proceed if the user declines.
5. If `design.md` lists **ADR candidates**, offer to record them now (Skill tool: `mattpocock-skills:domain-modeling`). If its open questions include external facts (a library's capability, an API's behaviour, a version difference), offer `/mra-research <question> --change <change-id>` and fold the answers in through `openspec-update-change`.
6. End with the change id and the next command: `/mra-track <change-id> /c`. This replaces the next step that `openspec-propose` suggests and that `openspec status` prints (the `openspec-apply-change` skill, `openspec instructions apply`): in mra-flow, tasks go to beads before any code.

## Rules

- Show the model at work: `Model: <model> (<role>)` at the phase start, with every subagent dispatch and whenever it changes; see `.mra-flow/docs/agents/model-display.md`.
- **Roadmap impact.** Work found here that deserves its own slice, a change grown past its range, a new dependency or a slice made unnecessary: record it on the epic and recommend `/mra-roadmap` with its ready prompt in the close summary, as *Roadmap impact* in `.mra-flow/docs/agents/roadmap.md` says. Never build that work here, never create its epic, never block the phase.
- Never write code or create beads issues in this phase.
- Do not commit; list the changed files and let the user decide.
