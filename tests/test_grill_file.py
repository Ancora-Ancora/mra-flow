"""The grill file: decisions pass between phases in a file, never in the conversation."""
import re
import unittest

from tests.support import REPO_ROOT
from tests.test_mra_clear import cleared_commands

ORCHESTRATOR = REPO_ROOT / "payload" / "orchestrator"
SKILLS = ORCHESTRATOR / ".claude" / "skills"
AGENTS = ORCHESTRATOR / ".mra-flow" / "docs" / "agents"
RULE = "`.mra-flow/docs/agents/grill-file.md`"
PATH = "`docs/grill/<change-id>.md`"


def skill(name: str) -> str:
    return (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")


def line(name: str, start: str) -> str:
    return next(x for x in skill(name).splitlines() if x.strip().startswith(start))


class GrillFileTest(unittest.TestCase):
    def test_every_skill_the_rule_names_points_to_it(self):
        rule = (AGENTS / "grill-file.md").read_text(encoding="utf-8")
        names = set(re.findall(r"`/(mra-[a-z-]+)`", rule.split("\n\n")[1]))
        self.assertEqual(len(names), 8)
        for name in names:
            self.assertIn(RULE, skill(name), name)

    def test_grill_writes_on_each_reply(self):
        text = skill("mra-grill")
        self.assertIn("**On each reply, first write its outcome to the grill file**", text)
        self.assertLess(text.index("4. **Grill file.**"), text.index("mattpocock-skills:grilling"))
        self.assertIn("resume from it", text)

    def test_propose_reads_the_file_and_not_the_conversation(self):
        text = skill("mra-propose")
        self.assertIn("never the conversation", text)
        self.assertIn("- Missing → stop", text)
        self.assertIn("**Every decision has landed.**", text)
        self.assertIn("ask the user before leaving it out", text)
        schema = (ORCHESTRATOR / "openspec" / "schemas" / "mra-flow" / "schema.yaml").read_text(encoding="utf-8")
        self.assertIn(PATH, schema)

    def test_nothing_is_carried_by_the_close_summary(self):
        for path in [*SKILLS.glob("mra-*/SKILL.md"), *AGENTS.glob("*.md"), ORCHESTRATOR / ".mra-flow" / "CLAUDE.md"]:
            self.assertNotRegex(path.read_text(encoding="utf-8").lower(), "carried decision", path)

    def test_archive_moves_the_file_before_archiving(self):
        step = line("mra-archive", "4. **Archive.**")
        self.assertLess(step.index("openspec/changes/<change-id>/grill.md"), step.index("openspec-archive-change"))

    def test_close_summaries_recommend_the_next_command_with_c(self):
        closing = {"mra-roadmap": "- the next command:", "mra-grill": "- The next command:", "mra-propose": "6. End with",
                   "mra-track": "7. End with", "mra-build": "10. When every", "mra-verify": "10. End with",
                   "mra-fix": "5. End with", "mra-qa-ui": "10. **Result:**", "mra-prototype": "8. End with",
                   "mra-research": "6. End with", "mra-archive": "8. **Orchestrator commit.**"}
        takes_c = cleared_commands()
        for name, start in closing.items():
            commands = [c for c in re.findall(r"`/(mra-[a-z-]+ <change-id[^`]*)`", line(name, start))
                        if c.split()[0] in takes_c]
            self.assertTrue(commands, name)
            for command in commands:
                self.assertTrue(command.endswith(" /c"), f"{name}: {command}")
        # exploring writes nothing: clearing before the grill would lose it
        self.assertIn("**without `/c`**", skill("mra-explore"))


if __name__ == "__main__":
    unittest.main()
