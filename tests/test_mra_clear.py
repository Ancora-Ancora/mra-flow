"""The mra-clear mod: the trailing `/c` of the mra-* commands."""
import json
import re
import shutil
import subprocess
import unittest

from tests.support import REPO_ROOT, TmpTestCase, fake_env

ORCHESTRATOR = REPO_ROOT / "payload" / "orchestrator"
SKILLS = ORCHESTRATOR / ".claude" / "skills"
MOD = SKILLS / "mra-clear"
RULES = ORCHESTRATOR / ".mra-flow" / "CLAUDE.md"
REFERENCE = ORCHESTRATOR / ".mra-flow" / "docs" / "agents" / "orchestrator.md"


def cleared_commands() -> set[str]:
    source = (MOD / "hooks" / "register.ts").read_text(encoding="utf-8")
    return set(re.findall(r"'(mra-[a-z-]+)'", re.search(r"new Set\(\[(.*?)\]\)", source, re.S).group(1)))


class MraClearTest(TmpTestCase):
    def test_manifest_and_module(self):
        plugin = json.loads((MOD / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(plugin["name"], MOD.name)
        hooks = json.loads((MOD / "hooks" / "hooks.json").read_text(encoding="utf-8"))
        for module in hooks["modules"]:
            self.assertTrue((MOD / "hooks" / module).is_file(), module)

    def test_commands_exist_and_match_the_docs(self):
        commands = cleared_commands()
        for name in commands:
            self.assertTrue((SKILLS / name / "SKILL.md").is_file(), name)
        section = REFERENCE.read_text(encoding="utf-8").split("\n## Clearing before a command\n")[1].split("\n## ")[0]
        allowed = next(x for x in section.splitlines() if x.startswith("- **Clears:**"))
        self.assertEqual({f"mra-{x}" for x in re.findall(r"`([a-z-]+)`", allowed)}, commands)

    def test_skills_cover_a_session_without_the_mod(self):
        # Tried in a real session: a rule in CLAUDE.md alone is not followed, the skill starts
        # with "/c" in its argument. The line has to be in the skill, before its first section.
        for name in cleared_commands():
            text = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("If `$ARGUMENTS` ends with `/c`", text.split("\n## ")[0], name)

    def test_rules_point_to_the_reference(self):
        self.assertIn("*Clearing before a command* in `.mra-flow/docs/agents/orchestrator.md`",
                      RULES.read_text(encoding="utf-8"))

    @unittest.skipUnless(shutil.which("claude"), "claude not installed")
    def test_behaviour(self):
        mod = self.tmp / MOD.name
        shutil.copytree(MOD, mod)
        shutil.copy2(REPO_ROOT / "tests" / "mods" / "mra-clear.test.ts", mod / "hooks" / "register.test.ts")
        done = subprocess.run(["claude", "plugin", "test", str(mod)], cwd=self.tmp, env=fake_env(self.tmp),
                              capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)


if __name__ == "__main__":
    unittest.main()
