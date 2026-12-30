import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

PAYLOAD = Path(__file__).resolve().parent.parent / "payload"

# A `bd create` command, possibly continued over several lines with `\`.
BD_CREATE = re.compile(r"bd create(?:[^\n`]|\\\n)*")


class BdCreateCommandsTest(unittest.TestCase):
    def test_no_parent_and_discovered_from_on_the_same_issue(self):
        # bd rejects `--parent X --deps discovered-from:X`: the parent-child
        # link already exists, so the second dependency on X fails the create.
        offenders = []
        for path in sorted(PAYLOAD.rglob("*.md")):
            for command in BD_CREATE.findall(path.read_text(encoding="utf-8")):
                parent = re.search(r"--parent (\S+)", command)
                found = re.search(r"discovered-from:([^\s`\"]+)", command)
                if parent and found and parent.group(1) == found.group(1):
                    offenders.append(f"{path.relative_to(PAYLOAD)}: {command.strip()}")
        self.assertEqual(offenders, [])


SKILLS = PAYLOAD / "orchestrator" / ".claude" / "skills"


class PlanCheckTest(unittest.TestCase):
    def test_shared_plan_check_section_exists_and_is_referenced(self):
        # mra-update, mra-verify and mra-archive point to the Plan check of
        # mra-track by its heading: renaming it silently breaks them.
        track = (SKILLS / "mra-track" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("\n## Plan check\n", track)
        for skill in ("mra-update", "mra-verify", "mra-archive"):
            text = (SKILLS / skill / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("*Plan check* of `/mra-track`", text, skill)

    def test_task_issues_carry_task_metadata(self):
        # The task -> issue link is the `task` metadata, not an append-only
        # map in the epic notes.
        track = (SKILLS / "mra-track" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn('--metadata \'{"task":"X.Y"}\'', track)
        self.assertNotIn("--append-notes \"tasks.md map", track)


QA_UI = PAYLOAD / "orchestrator" / ".mra-flow" / "qa-ui" / "smoke.mjs"


class QaUiTest(unittest.TestCase):
    def skill(self, name):
        return (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")

    def test_skills_that_run_the_qa_ui_steps_point_to_its_file(self):
        # mra-qa-ui has disable-model-invocation: callers follow its file.
        for name in ("mra-verify", "mra-hotfix"):
            self.assertIn("`.claude/skills/mra-qa-ui/SKILL.md`", self.skill(name), name)
        self.assertIn("qa-ui:", self.skill("mra-archive"))

    def test_qa_ui_findings_enter_the_bug_flow(self):
        text = self.skill("mra-qa-ui")
        creates = BD_CREATE.findall(text)
        in_scope = [c for c in creates if "--parent <epic>" in c]
        self.assertTrue(in_scope)
        for command in in_scope:
            self.assertIn("-t bug", command)
            self.assertIn("verify,qa-ui", command)
        self.assertTrue(any("needs-triage" in c and "--parent" not in c for c in creates))

    def test_plan_example_is_valid_json_for_the_runner(self):
        text = self.skill("mra-qa-ui")
        block = re.search(r"```json\n(.*?)```", text, re.S).group(1)
        plan = json.loads(block)
        self.assertIsInstance(plan["baseUrl"], str)
        for page in plan["pages"]:
            role = page.get("role", "anonymous")
            self.assertTrue(role == "anonymous" or role in plan["roles"], role)
        self.assertIn("smoke.mjs", text)

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_runner_parses_and_rejects_a_bad_plan(self):
        done = subprocess.run(["node", "--check", str(QA_UI)], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            plan = Path(tmp) / "plan.json"
            plan.write_text('{"baseUrl": "http://localhost", "pages": [{"path": "/", "role": "ghost"}]}')
            done = subprocess.run(["node", str(QA_UI), str(plan)], capture_output=True, text=True, cwd=tmp)
        self.assertEqual(done.returncode, 2)
        self.assertIn("unknown role ghost", done.stderr)

class NoRemovedOpenSpecCommandsTest(unittest.TestCase):
    def test_payload_names_no_opsx_command(self):
        # OpenSpec 2.0 removed the /opsx:* slash commands; each is now a skill.
        hits = [str(f.relative_to(PAYLOAD)) for f in PAYLOAD.rglob("*")
                if f.is_file() and "/opsx:" in f.read_text(encoding="utf-8", errors="ignore")]
        self.assertEqual(hits, [])


if __name__ == "__main__":
    unittest.main()


UI_PREVIEW = PAYLOAD / "orchestrator" / ".mra-flow" / "docs" / "agents" / "ui-preview.md"


class UiPreviewTest(unittest.TestCase):
    def test_rule_file_exists_and_names_the_three_previews(self):
        text = UI_PREVIEW.read_text(encoding="utf-8")
        for line in ("preview: prototype docs/prototypes/<slug>.md", "preview: sketch accepted", "preview: declined (<reason>)"):
            self.assertIn(line, text)

    def test_skills_that_ask_or_use_the_preview_point_to_the_rule(self):
        # One definition of "which screen needs which preview": every skill
        # that asks for a preview or reads its outcome points to the same file.
        for name in ("mra-roadmap", "mra-grill", "mra-propose", "mra-update", "mra-prototype"):
            text = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("`.mra-flow/docs/agents/ui-preview.md`", text, name)

    def test_prototype_verdict_is_written_to_a_note(self):
        text = (SKILLS / "mra-prototype" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("docs/prototypes/<slug>.md", text)
        qa = (SKILLS / "mra-qa-ui" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("docs/prototypes/<slug>.md", qa)

    def test_build_does_not_ask_for_a_preview(self):
        text = (SKILLS / "mra-build" / "SKILL.md").read_text(encoding="utf-8")
        self.assertNotIn("ui-preview.md", text)


MODULE_DESIGN = PAYLOAD / "orchestrator" / ".mra-flow" / "docs" / "agents" / "module-design.md"
DESIGN_TEMPLATE = PAYLOAD / "orchestrator" / "openspec" / "schemas" / "mra-flow" / "templates" / "design.md"


class ModuleDesignTest(unittest.TestCase):
    def skill(self, name):
        return (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")

    def test_rule_file_names_the_skill_the_procedure_and_the_section(self):
        text = MODULE_DESIGN.read_text(encoding="utf-8")
        for part in ("`mattpocock-skills:codebase-design`", "`DESIGN-IT-TWICE.md`", "`## Module design`", "module design: declined (<reason>)"):
            self.assertIn(part, text)

    def test_skills_that_run_or_flag_it_point_to_the_rule(self):
        for name in ("mra-roadmap", "mra-propose", "mra-update"):
            self.assertIn("`.mra-flow/docs/agents/module-design.md`", self.skill(name), name)
        for name in ("mra-propose", "mra-update"):
            self.assertIn("`mattpocock-skills:codebase-design`", self.skill(name), name)

    def test_design_template_has_the_section(self):
        self.assertIn("\n## Module design\n", DESIGN_TEMPLATE.read_text(encoding="utf-8"))

    def test_late_phases_do_not_run_it(self):
        # Once tasks and a plan exist, a new interface means redoing specs and plan.
        for name in ("mra-grill", "mra-build", "mra-verify", "mra-fix", "mra-hotfix"):
            self.assertNotIn("codebase-design", self.skill(name), name)


ROADMAP = PAYLOAD / "orchestrator" / ".mra-flow" / "docs" / "agents" / "roadmap.md"


class RoadmapTest(unittest.TestCase):
    def skill(self, name):
        return (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")

    def test_rule_file_defines_estimates_totals_actuals_and_beads(self):
        text = ROADMAP.read_text(encoding="utf-8")
        for heading in ("## The file", "## Totals", "## Actuals", "## Beads", "## Who writes what"):
            self.assertIn(f"\n{heading}\n", text)
        # ADR-0011: effort in effective hours, never days.
        for column in ("Estimate (h)", "Confidence", "Revised (h)", "Start (UTC)", "End (UTC)", "Actual (h)"):
            self.assertIn(column, text)
        self.assertNotIn("(d)", text)
        for line in ("`Estimate: <min>–<max> h`", "`Forecast: <min>–<max> h`", "`Progress: "):
            self.assertIn(line, text)

    def test_skills_use_mra_effort_for_the_figures(self):
        # Totals, actuals and the variance report come from the script, not
        # from agent arithmetic.
        self.assertIn("mra-effort measure", self.skill("mra-archive"))
        self.assertIn("mra-effort record", self.skill("mra-archive"))
        for name in ("mra-archive", "mra-propose", "mra-roadmap"):
            self.assertIn("mra-effort report", self.skill(name), name)
            self.assertNotIn("(d)", self.skill(name), name)

    def test_slice_epics_carry_the_estimate(self):
        # bd shows the estimate next to the work: the slice epic holds the
        # upper bound of the current range, in minutes.
        self.assertIn("--estimate", ROADMAP.read_text(encoding="utf-8"))
        self.assertIn("--estimate", self.skill("mra-roadmap"))
        self.assertIn("--estimate", self.skill("mra-propose"))

    def test_skills_that_read_or_write_a_roadmap_point_to_the_rule(self):
        # One definition of the roadmap format: every skill that touches a
        # roadmap points to the same file.
        for name in ("mra-roadmap", "mra-grill", "mra-propose", "mra-track", "mra-archive"):
            self.assertIn("`.mra-flow/docs/agents/roadmap.md`", self.skill(name), name)

    def test_roadmap_skill_has_all_modes_and_is_user_invoked(self):
        text = self.skill("mra-roadmap")
        self.assertIn("disable-model-invocation: true", text)
        for mode in ("--from <map-epic>", "--retro [<initiative>, default go-live]", "**revise**"):
            self.assertIn(mode, text)

    def test_slice_epics_are_found_by_slice_metadata_as_json(self):
        # Same pitfall as the task metadata: a JSON string, never --set-metadata.
        text = ROADMAP.read_text(encoding="utf-8")
        self.assertIn("--metadata '{\"slice\":\"<change-id>\"}'", text)
        self.assertIn("--metadata-field slice=<change-id>", text)
        self.assertNotIn("--set-metadata slice", text)

    def test_roadmap_may_create_issues(self):
        claude = (PAYLOAD / "orchestrator" / ".mra-flow" / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertIn("only in `/mra-roadmap` (initiative and slice epics, never tasks)", claude)

    def test_roadmap_recommends_prototype_and_research_only_for_cut_or_size(self):
        text = self.skill("mra-roadmap")
        self.assertIn("**Stuck questions.**", text)
        self.assertIn("`/mra-research <question>`", text)
        self.assertIn("`/mra-prototype <question>`", text)
        self.assertIn("changes the cut", text)

    def test_ui_preview_cell_can_point_to_a_done_prototype(self):
        rule = ROADMAP.read_text(encoding="utf-8")
        self.assertIn("`prototype docs/prototypes/<slug>.md`", rule)
        self.assertIn("UI preview* cell", self.skill("mra-grill"))

    def test_grill_suggests_a_roadmap_before_and_after(self):
        text = self.skill("mra-grill")
        self.assertEqual(text.count("`/mra-roadmap <topic>`"), 2)

    def test_grill_impact_is_recorded_on_the_slice_epic_and_read_by_revise(self):
        # The close summary alone is lost on /clear: the grill appends its
        # roadmap impact to the slice epic, and revise reads it from there.
        rule = ROADMAP.read_text(encoding="utf-8")
        self.assertIn("\n## Roadmap impact\n", rule)
        note = '--append-notes "Roadmap impact (<phase> <YYYY-MM-DD>): <kind>: <finding>; <kind>: <finding>"'
        self.assertIn(note, rule)
        self.assertIn('--notes-contains "Roadmap impact (" --all', rule)
        self.assertIn("processed roadmap impact (<phase> <YYYY-MM-DD>)", rule)
        grill = self.skill("mra-grill")
        self.assertIn("*Roadmap impact* in `.mra-flow/docs/agents/roadmap.md`", grill)
        self.assertIn("(phase `grill`)", grill)
        self.assertIn("--append-notes", grill)
        self.assertIn("Never edit a roadmap", grill)
        self.assertIn("`/mra-roadmap <initiative>`", grill)
        roadmap = self.skill("mra-roadmap")
        self.assertIn("*Roadmap impact* in `.mra-flow/docs/agents/roadmap.md`", roadmap)
        self.assertIn("unprocessed impact notes", roadmap)
        self.assertIn("each finding", roadmap)
        self.assertIn("processed roadmap impact (<phase> <date>)", roadmap)
        self.assertIn("unprocessed roadmap impact notes on any epic", roadmap)
        self.assertNotIn("Roadmap impact from a grill", rule + grill + roadmap)

    def test_every_phase_records_and_recommends_roadmap_impact(self):
        # Work that deserves its own slice can surface in any phase: each one
        # records it on the epic and recommends /mra-roadmap with a ready
        # prompt; only /mra-roadmap creates the epic.
        rule = ROADMAP.read_text(encoding="utf-8")
        for kind in ("**new slice**", "**larger**", "**dependency**", "**not needed**"):
            self.assertIn(kind, rule)
        self.assertIn("`/mra-roadmap <topic: what the new work delivers, repos; found in <change-id> (<phase>)>`", rule)
        self.assertIn("| every other phase |", rule)
        phases = ("mra-propose", "mra-track", "mra-build", "mra-verify", "mra-qa-ui", "mra-fix",
                  "mra-update", "mra-hotfix", "mra-archive", "mra-prototype")
        for name in phases:
            text = self.skill(name)
            self.assertIn("- **Roadmap impact.**", text, name)
            self.assertIn("*Roadmap impact* in `.mra-flow/docs/agents/roadmap.md`", text, name)
            self.assertIn("never create its epic", text, name)
        for name in ("mra-build", "mra-verify", "mra-fix"):
            self.assertIn("`Roadmap impact:` lines", self.skill(name), name)
        self.assertIn("**Follow-ups**, for a slice", self.skill("mra-archive"))
        claude = (PAYLOAD / "orchestrator" / ".mra-flow" / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertIn("*Roadmap impact* in `.mra-flow/docs/agents/roadmap.md`", claude)
        diagram = (PAYLOAD / "orchestrator" / ".mra-flow" / "docs" / "mra-flow.md").read_text(encoding="utf-8")
        self.assertIn('propose & build & verify & fix & update & hotfix -. "roadmap impact (epic notes)" .-> roadmap', diagram)
        self.assertIn('grill -. "roadmap impact (epic notes), topic too large" .-> roadmap', diagram)

    def test_late_phases_recommend_retro_once(self):
        rule = ROADMAP.read_text(encoding="utf-8")
        self.assertIn("\n## A roadmap found missing late\n", rule)
        self.assertIn("roadmap: declined (<reason>)", rule)
        for name in ("mra-propose", "mra-archive"):
            text = self.skill(name)
            self.assertIn("*A roadmap found missing late*", text, name)
            self.assertIn("`/mra-roadmap --retro` once", text, name)
            self.assertIn("`/mra-roadmap <initiative>`", text, name)

    def test_one_initiative_per_project(self):
        rule = ROADMAP.read_text(encoding="utf-8")
        self.assertIn("\n## One initiative per project\n", rule)
        self.assertIn("`go-live` by default", rule)
        self.assertIn("uses the name typed on the command instead", rule)
        self.assertIn("merged into initiative <initiative>", rule)
        self.assertIn("propose `go-live` as that argument", self.skill("mra-roadmap"))
        text = self.skill("mra-roadmap")
        self.assertIn("*One initiative per project*", text)
        self.assertIn("archived ones included", text)

    def test_retro_builds_every_slice_with_estimates_and_actuals(self):
        rule = ROADMAP.read_text(encoding="utf-8")
        self.assertIn("\n## Retro estimates\n", rule)
        self.assertIn("`retro`", rule)
        self.assertIn("**without looking at its actual**", rule)
        self.assertIn("\n## A roadmap in days\n", rule)
        text = self.skill("mra-roadmap")
        for source in ("archived changes", "in-flight changes", "every other `docs/roadmap/*.md`",
                       "open epics in beads"):
            self.assertIn(source, text)
        self.assertIn("only which to **leave out**", text)
        self.assertIn("the done slices too", text)

    def test_unnamed_commands_are_inferred_and_shown_apart(self):
        rule = ROADMAP.read_text(encoding="utf-8")
        self.assertIn("**inferred** stretches", rule)
        self.assertIn("`--no-infer`", rule)
        self.assertIn("**so far**", rule)
        self.assertIn("inferred stretches", self.skill("mra-archive"))
        self.assertIn("`inferred` stretches", self.skill("mra-roadmap"))

    def test_actuals_heading_is_never_written_by_hand(self):
        self.assertIn("never write the heading by hand", ROADMAP.read_text(encoding="utf-8"))
        self.assertIn("Never write the `## Actuals by phase` heading by hand", self.skill("mra-roadmap"))


MODEL_DISPLAY = PAYLOAD / "orchestrator" / ".mra-flow" / "docs" / "agents" / "model-display.md"


class ModelDisplayTest(unittest.TestCase):
    def test_rule_file_defines_the_model_line(self):
        text = MODEL_DISPLAY.read_text(encoding="utf-8")
        self.assertIn("`Model: <model> (<role>)`", text)
        self.assertIn("subagentStatusLine", text)

    def test_every_phase_skill_points_to_the_rule(self):
        # The user always sees which model runs each phase and each subagent:
        # every mra-* skill points to the same rule.
        for path in sorted(SKILLS.glob("mra-*/SKILL.md")):
            self.assertIn("`.mra-flow/docs/agents/model-display.md`", path.read_text(encoding="utf-8"), path.parent.name)

    def test_build_progress_block_has_a_model_line(self):
        text = (SKILLS / "mra-build" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("Model          ", text)
        self.assertIn("three-line progress block", text)

    def test_build_progress_block_opens_every_visible_message(self):
        # Short messages are where the block got dropped: wait notices, side
        # answers while a subagent runs, and the text that ends a turn.
        build = (SKILLS / "mra-build" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("**Every visible message, no exceptions:**", build)
        self.assertIn("a one-line wait notice", build)
        self.assertIn("an answer to a side question the user asks while a subagent runs", build)
        self.assertIn("the end-of-turn text", build)
        self.assertIn("never skip it because the message is short", build)

    def test_build_progress_block_shows_hours_left_from_task_estimates(self):
        # The hours left after each bar come from the estimates /mra-track
        # writes on every task, read back from beads.
        build = (SKILLS / "mra-build" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("] ~08h 00m left | mra-build <change-id>", build)
        self.assertIn("] ~00h 25m left | spec review | [<bd-id>] <title>", build)
        self.assertIn("never decimal hours", build)
        self.assertNotRegex(build, r"~\d+\.\d h left")
        self.assertNotRegex(build, r"~(\d|\d\dh \d)[hm]\b")
        self.assertIn("**Hours left:**", build)
        self.assertIn("`estimated_minutes`", build)
        self.assertIn("*Task estimates* of `/mra-track`", build)
        self.assertEqual(build.count("-t bug --parent <epic> -l repo:<key> --estimate <minutes>"), 2)
        track = (SKILLS / "mra-track" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("\n## Task estimates\n", track)
        self.assertIn("--metadata '{\"task\":\"X.Y\",\"weight\":<weight>}' --estimate <minutes> --silent", track)
        # tasks added by /mra-update add hours: the unit comes from the
        # recorded weights, not from what is left of the budget
        self.assertIn("the unit is not recomputed from `B`", track)
        self.assertIn("added work adds hours", track)
        # the block is printed by the script, never drawn by hand, and again
        # after /mra-update changes the epic's children
        self.assertIn(".mra-flow/bin/mra-progress <epic> --change <change-id>", build)
        self.assertIn("Never draw it by hand", build)
        self.assertIn("after every `/mra-update` that changed the epic's children", build)
        self.assertIn("print the progress block again", build)
        self.assertIn("**build share**", track)
        self.assertIn("*Task estimates* of `/mra-track`", (SKILLS / "mra-update" / "SKILL.md").read_text(encoding="utf-8"))
        diagram = (PAYLOAD / "orchestrator" / ".mra-flow" / "docs" / "mra-flow.md").read_text(encoding="utf-8")
        self.assertIn("hours left from task estimates · printed by mra-progress", diagram)


class ModelRecordTest(unittest.TestCase):
    def test_models_are_recorded_on_the_issue(self):
        # Which model did each task's work stays on the issue, after the
        # conversation is gone.
        rule = MODEL_DISPLAY.read_text(encoding="utf-8")
        self.assertIn("\n## Record\n", rule)
        self.assertIn("--set-metadata models=", rule)
        for name in ("mra-build", "mra-fix", "mra-hotfix", "mra-verify"):
            text = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("--set-metadata models=", text, name)


class EffortBreakdownSkillTest(unittest.TestCase):
    def test_archive_shows_the_breakdown(self):
        text = (SKILLS / "mra-archive" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("mra-effort breakdown <change-id>", text)
        self.assertIn("every change", text)

    def test_build_names_the_bd_id_in_dispatch_prompts(self):
        text = (SKILLS / "mra-build" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("name the bd id in every dispatch prompt", text)
        self.assertIn("mra-effort breakdown", text)


class SessionStartChecksTest(unittest.TestCase):
    """The hooks' "now" answers follow these skills' files: keep the names and commands in step."""

    def skill(self, name):
        return (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")

    def test_update_commands_exist_and_only_the_user_starts_them(self):
        for name in ("mra-flow-version-check", "mra-flow-update"):
            text = self.skill(name)
            self.assertIn(f"name: {name}\n", text)
            self.assertIn("disable-model-invocation: true", text)
            self.assertIn("python3 .mra-flow/hooks/check-update.py check", text)

    def test_update_installs_through_the_installer_after_confirmation(self):
        text = self.skill("mra-flow-update")
        self.assertIn("install.sh --update v<target>", text)
        self.assertIn("AskUserQuestion", text)

    def test_mra_drift_acknowledges_the_hook_only_when_complete(self):
        text = self.skill("mra-drift")
        self.assertIn("python3 .mra-flow/hooks/check-drift.py ack", text)
        self.assertIn("Only when run without a capability argument", text)


class ChangeMraFlowTest(unittest.TestCase):
    def test_change_skill_works_in_the_source_clone_and_asks_before_releasing(self):
        text = (SKILLS / "mra-flow-change" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("disable-model-invocation: true", text)
        self.assertIn("MRA_FLOW_SRC", text)
        self.assertIn("<clone>/payload/orchestrator/<rel>", text)
        self.assertIn("AskUserQuestion", text)

    def test_guard_names_the_change_skill(self):
        guard = (PAYLOAD / "orchestrator/.mra-flow/hooks/guard-installed.py").read_text(encoding="utf-8")
        self.assertIn("/mra-flow-change", guard)


TEST_ECONOMY = PAYLOAD / "orchestrator" / ".mra-flow" / "docs" / "agents" / "test-economy.md"


class TestEconomyTest(unittest.TestCase):
    def test_rule_file_has_the_exception_and_the_subagent_brief(self):
        # mra-build points to the brief by its heading.
        text = TEST_ECONOMY.read_text(encoding="utf-8")
        for heading in ("## The rule", "## The exception", "## The brief for subagents"):
            self.assertIn(f"\n{heading}\n", text)

    def test_skills_that_run_tests_point_to_the_rule(self):
        for name in ("mra-build", "mra-verify", "mra-qa-ui", "mra-fix", "mra-hotfix", "mra-archive"):
            text = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("`.mra-flow/docs/agents/test-economy.md`", text, name)


JUDGMENT = PAYLOAD / "orchestrator" / ".mra-flow" / "docs" / "agents" / "independent-judgment.md"


class IndependentJudgmentTest(unittest.TestCase):
    def test_rule_file_has_the_limits_and_the_subagent_brief(self):
        # mra-build points to the brief by its heading.
        text = JUDGMENT.read_text(encoding="utf-8")
        for heading in ("## The rule", "## Its limits", "## The brief for subagents"):
            self.assertIn(f"\n{heading}\n", text)

    def test_skills_that_act_on_other_agents_output_point_to_the_rule(self):
        for name in ("mra-build", "mra-verify", "mra-fix", "mra-hotfix"):
            text = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("`.mra-flow/docs/agents/independent-judgment.md`", text, name)


class StatusCommandsTest(unittest.TestCase):
    def test_status_skills_run_their_script_read_only(self):
        for name, script in (("mra-status", ".mra-flow/bin/mra-status"),
                             ("mra-roadmap-status", ".mra-flow/bin/mra-effort overview")):
            text = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn(script, text)
            self.assertIn("Read-only", text)
            for doc in (".mra-flow/CLAUDE.md", ".mra-flow/docs/mra-flow.md"):
                self.assertIn(f"/{name}", (PAYLOAD / "orchestrator" / doc).read_text(encoding="utf-8"), doc)
