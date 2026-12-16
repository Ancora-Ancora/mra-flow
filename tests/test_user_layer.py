import json
import os
import shutil
import tempfile
from pathlib import Path

from installer import reconcile as rc
from installer import shared_files as sf
from tests.support import (TmpTestCase, calls, fake_env, git, make_orchestrator, make_package,
                           run_install, snapshot)


class UserLayerTest(TmpTestCase):
    def setUp(self):
        super().setUp()
        self.pkg = make_package(self.tmp)
        self.env = fake_env(self.tmp)
        self.claude = Path(self.env["CLAUDE_CONFIG_DIR"])
        self.excludes = Path(self.env["XDG_CONFIG_HOME"]) / "git" / "ignore"

    def user(self):
        done = run_install(self.pkg, "--user", self.env)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        return done.stdout

    def test_fresh_user_install(self):
        self.user()
        hook = self.claude / sf.HOOK_SCRIPT
        self.assertTrue(os.access(hook, os.X_OK))
        self.assertTrue((self.claude / "mra-flow/CLAUDE.md").is_file())
        self.assertTrue((self.claude / "agents/Explore.md").is_file())
        self.assertEqual(rc.load_manifest(self.claude, rc.USER_STATE).version, "0.1.0")
        self.assertEqual((self.claude / "CLAUDE.md").read_text(), sf.USER_IMPORT_LINE + "\n")
        settings = json.loads((self.claude / "settings.json").read_text())
        self.assertEqual(settings, {"hooks": {"SessionStart": [sf.hook_entry(self.claude)]}})
        self.assertFalse(self.excludes.exists())  # the hook ignores handoff/ per repo

    def skill(self, name="openspec-propose"):
        return self.claude / "skills" / name

    def test_installs_openspec_skills_as_real_directories(self):
        out = self.user()
        self.assertIn("installed 7 OpenSpec skills", out)
        for name in ("openspec", "openspec-explore", "openspec-propose", "openspec-update-change",
                     "openspec-sync-specs", "openspec-archive-change"):
            self.assertFalse(self.skill(name).is_symlink(), name)
            self.assertTrue((self.skill(name) / "SKILL.md").is_file(), name)
        self.assertIn("openspec init --scope global --tools claude", "\n".join(calls(self.tmp)))
        self.assertIn("--force", "\n".join(calls(self.tmp)))

    def test_rerun_replaces_managed_copies_that_openspec_sees_as_edits(self):
        # OpenSpec >= 2.4 refuses to overwrite real skill dirs it did not write (the
        # copies, some hidden from the model) unless init gets --force.
        self.user()
        out = self.user()
        self.assertNotIn("warning:", out)
        self.assertIn("installed 7 OpenSpec skills", out)

    def test_unused_openspec_skills_are_hidden_from_the_model(self):
        # mra-explore, mra-sync and mra-drift call explore and sync-specs through the
        # Skill tool, which refuses a hidden skill: only the unused ones are hidden.
        self.user()
        for name in ("openspec", "openspec-apply-change"):
            text = (self.skill(name) / "SKILL.md").read_text()
            self.assertTrue(text.startswith(f"---\nname: {name}\n"), name)
            self.assertEqual(text.count("disable-model-invocation: true"), 1, name)
            self.assertIn("disable-model-invocation: true\n---\n", text, name)
        for name in ("openspec-explore", "openspec-propose", "openspec-update-change",
                     "openspec-sync-specs", "openspec-archive-change"):
            self.assertNotIn("disable-model-invocation", (self.skill(name) / "SKILL.md").read_text(), name)
        self.user()  # a rerun does not add the line twice
        self.assertEqual((self.skill("openspec") / "SKILL.md").read_text()
                         .count("disable-model-invocation"), 1)

    def test_openspec_skills_survive_losing_agents_dir(self):
        self.user()
        shutil.rmtree(Path(self.env["HOME"]) / ".agents")  # a rebuilt dev container
        self.assertTrue((self.skill() / "SKILL.md").is_file())

    def test_openspec_init_dir_dropped_from_registry(self):
        registry = Path(self.env["XDG_DATA_HOME"]) / "openspec/projects.json"
        registry.parent.mkdir(parents=True)
        registry.write_text(json.dumps({"projects": ["/work/mine"]}))
        self.user()
        self.assertEqual(json.loads(registry.read_text())["projects"], ["/work/mine"])
        self.assertEqual(list(Path(tempfile.gettempdir()).glob("mra-flow-openspec-*")), [])

    def test_rerun_refreshes_openspec_skills(self):
        self.user()
        self.assertIn("1.16.0", (self.skill() / "SKILL.md").read_text())
        self.env["FAKE_OPENSPEC_VERSION"] = "2.3.0"
        self.user()
        self.assertIn("2.3.0", (self.skill() / "SKILL.md").read_text())

    def test_replaces_broken_skill_link(self):
        self.skill().parent.mkdir(parents=True)
        self.skill().symlink_to(self.tmp / "gone")
        self.user()
        self.assertFalse(self.skill().is_symlink())
        self.assertTrue((self.skill() / "SKILL.md").is_file())

    def test_missing_openspec_warns_and_skips(self):
        empty = self.tmp / "empty-bin"
        empty.mkdir()
        self.env["PATH"] = str(empty)
        out = self.user()
        self.assertIn("warning: openspec not found on PATH", out)
        self.assertFalse(self.skill().exists())
        self.assertTrue((self.claude / "mra-flow/CLAUDE.md").is_file())

    def test_failing_openspec_init_warns_and_skips(self):
        self.env["FAKE_OPENSPEC_FAIL_GLOBAL"] = "1"
        out = self.user()
        self.assertIn("warning: `openspec init --scope global --tools claude` failed: boom", out)
        self.assertFalse(self.skill().exists())

    def test_user_reinstall_is_noop(self):
        self.user()
        before = snapshot(Path(self.env["HOME"]))
        self.user()
        self.assertEqual(snapshot(Path(self.env["HOME"])), before)

    def test_keeps_existing_user_claude_md_and_settings(self):
        self.claude.mkdir(parents=True)
        (self.claude / "CLAUDE.md").write_text("# Me\nBe terse.\n")
        (self.claude / "settings.json").write_text('{"model": "opus"}')
        self.user()
        self.assertTrue((self.claude / "CLAUDE.md").read_text().startswith("# Me\nBe terse.\n"))
        self.assertEqual(json.loads((self.claude / "settings.json").read_text())["model"], "opus")

    def test_adopts_identical_explore_agent(self):
        agent = self.claude / "agents/Explore.md"
        agent.parent.mkdir(parents=True)
        agent.write_bytes((self.pkg / "payload/user/agents/Explore.md").read_bytes())
        (self.claude / "agents/Mine.md").write_text("my own agent\n")
        self.user()
        self.assertIn("agents/Explore.md", rc.load_manifest(self.claude, rc.USER_STATE).files)
        self.assertEqual((self.claude / "agents/Mine.md").read_text(), "my own agent\n")

    def test_user_conflict_refuses(self):
        (self.claude / "mra-flow").mkdir(parents=True)
        (self.claude / "mra-flow/CLAUDE.md").write_text("hand-written\n")
        done = run_install(self.pkg, "--user", self.env)
        self.assertEqual(done.returncode, 1)
        self.assertIn("mra-flow/CLAUDE.md", done.stdout)
        self.assertFalse((self.claude / "settings.json").exists())

    def test_orchestrator_warns_until_user_layer_installed(self):
        orch = make_orchestrator(self.tmp)
        out = run_install(self.pkg, orch, self.env).stdout
        self.assertIn("run install.sh --user", out)
        self.user()
        out = run_install(self.pkg, orch, self.env).stdout
        self.assertNotIn("run install.sh --user", out)
        self.assertEqual(git(orch, "config", "beads.role"), "maintainer")
