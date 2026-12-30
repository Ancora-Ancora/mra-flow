import json
import os
import shutil
import subprocess
import sys

from tests.support import REPO_ROOT, TmpTestCase, git, make_orchestrator

BIN = REPO_ROOT / "payload" / "orchestrator" / ".mra-flow" / "bin"
FAKE_BD = """#!{python}
import json, os, sys
data = json.load(open(os.environ["FAKE_BD"]))
if data is None:
    sys.exit(1)
if sys.argv[1] == "list":
    print(json.dumps(data["epics"]))
elif sys.argv[1] == "children":
    print(json.dumps(data["children"].get(sys.argv[2], [])))
else:
    print(json.dumps(data["issues"].get(sys.argv[2], [])))
"""


def issue(n, status="closed", kind="task", labels=(), **meta):
    return {"id": f"bd-1.{n}", "title": f"Issue {n}", "status": status, "issue_type": kind,
            "labels": list(labels), "metadata": meta, "updated_at": "2026-12-01T10:00:00Z"}


class MraStatusTest(TmpTestCase):
    def setUp(self):
        super().setUp()
        self.orch = make_orchestrator(self.tmp)
        (self.orch / ".mra-flow/bin").mkdir(parents=True)
        for name in ("mra-effort", "mra-status"):
            shutil.copy2(BIN / name, self.orch / ".mra-flow/bin" / name)
        self.logs = self.tmp / "logs"
        self.logs.mkdir()
        fakes = self.tmp / "fakes"
        fakes.mkdir()
        (fakes / "bd").write_text(FAKE_BD.format(python=sys.executable))
        (fakes / "bd").chmod(0o755)
        self.env = dict(os.environ, PATH=f"{fakes}{os.pathsep}{os.environ['PATH']}",
                        FAKE_BD=str(self.tmp / "bd.json"))
        self.beads([])

    def beads(self, children, notes="", status="open", tracked=True):
        epic = {"id": "bd-1", "status": status, "labels": ["openspec:add-a"], "notes": notes}
        (self.tmp / "bd.json").write_text(json.dumps(
            {"epics": [epic] if tracked and children else [], "children": {"bd-1": children}, "issues": {}}))

    def change(self, *files, name="add-a"):
        folder = self.orch / "openspec/changes" / name
        folder.mkdir(parents=True, exist_ok=True)
        for f in files:
            (folder / f).write_text("x")

    def grill(self, status, name="add-a"):
        (self.orch / "docs/grill").mkdir(parents=True, exist_ok=True)
        (self.orch / f"docs/grill/{name}.md").write_text(f"# {name}\n\n- Status: {status}\n")

    def worktree(self):
        repo = make_orchestrator(self.tmp, "code")
        tree = self.orch / ".worktrees/add-a/be"
        git(repo, "worktree", "add", "--quiet", str(tree), "-b", "change/add-a")
        return tree

    def run_status(self, *args):
        return subprocess.run([sys.executable, str(self.orch / ".mra-flow/bin/mra-status"),
                               "--logs", str(self.logs), *args], capture_output=True, text=True, env=self.env)

    def out(self, *args):
        done = self.run_status(*args)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout

    def assertRestart(self, command):
        self.assertEqual(self.out().splitlines()[0], f"RESTART FROM: /{command} add-a")

    def test_phases_before_beads_come_from_files(self):
        self.grill("open")
        self.assertRestart("mra-grill")
        self.grill("closed 2026-12-01")
        self.assertRestart("mra-propose")
        self.change("proposal.md")
        self.assertRestart("mra-propose")
        self.change("tasks.md")
        self.assertRestart("mra-track")

    def test_phases_from_beads(self):
        self.change("proposal.md", "tasks.md")
        passed = "verify 2026-12-01: PASS, 0 bugs, qa-ui: PASS"
        failed = "verify 2026-12-01: FAIL, 1 bugs, qa-ui: PASS"
        bug = issue(2, "open", "bug", ["verify"])
        for children, notes, command in (
            ([issue(1, "open")], "", "mra-build"),
            ([issue(1), issue(2, "open", "bug")], "", "mra-build"),  # a bug of the final review
            ([issue(1)], "", "mra-verify"),
            ([issue(1), bug], failed, "mra-fix"),
            ([issue(1), issue(2, "open", "bug", ["plan-drift"])], failed, "mra-update"),
            ([issue(1), issue(2, "closed", "bug", ["verify"])], failed, "mra-verify"),
            ([issue(1)], f"{failed}\n{passed}", "mra-archive"),
            ([issue(1), issue(2, "open", dropped="true")], passed, "mra-archive"),
        ):
            with self.subTest(command=command, notes=notes):
                self.beads(children, notes)
                self.assertRestart(command)

    def test_interrupted_task_and_uncommitted_work(self):
        self.change("proposal.md", "tasks.md", "plan.md")
        self.beads([issue(1, "in_progress"), issue(10, "open")])
        tree = self.worktree()
        (tree / "new.txt").write_text("x")
        git(tree, "-c", "user.name=T", "-c", "user.email=t@example.com",
            "commit", "--quiet", "--allow-empty", "-m", "bd-1.10 add-a: another task")
        out = self.out()
        self.assertIn("- Interrupted on: [bd-1.1] Issue 1\n  - no commit for it yet", out)
        self.assertIn(".worktrees/add-a/be: change/add-a, 1 UNCOMMITTED files, 1 commits ahead", out)
        git(tree, "-c", "user.name=T", "-c", "user.email=t@example.com",
            "commit", "--quiet", "--allow-empty", "-m", "bd-1.1 add-a: the task")
        self.assertIn("  - commit already there: be: ", self.out())

    def test_commits_after_a_pass_need_a_new_verify(self):
        self.change("proposal.md", "tasks.md")
        tree = self.worktree()
        note = f"verify 2026-12-01: PASS, 0 bugs, be@{git(tree, 'rev-parse', '--short', 'HEAD')} suite green"
        self.beads([issue(1)], note)
        self.assertRestart("mra-archive")
        git(tree, "-c", "user.name=T", "-c", "user.email=t@example.com",
            "commit", "--quiet", "--allow-empty", "-m", "later")
        self.assertRestart("mra-verify")
        self.beads([issue(1)], f"{note}\narchive 2026-12-02: PR open")  # aligned during the integration
        self.assertRestart("mra-archive")

    def test_last_command_ignores_the_status_commands(self):
        self.change("proposal.md", "tasks.md")
        records = [{"type": "user", "timestamp": f"2026-12-01T10:0{i}:00Z", "message": {
            "content": f"<command-name>/{name}</command-name>\n<command-args>{args}</command-args>"}}
            for i, (name, args) in enumerate((("mra-track", "add-a"), ("mra-status", ""), ("clear", "")))]
        (self.logs / "s1.jsonl").write_text("\n".join(map(json.dumps, records)))
        self.assertIn("Last mra command: /mra-track add-a (2026-12-01 10:00 UTC, session s1)", self.out())

    def test_beads_failure_is_said(self):
        self.change("proposal.md", "tasks.md")
        (self.tmp / "bd.json").write_text("null")
        self.assertIn("WARNING: beads did not answer", self.out())

    def test_nothing_in_flight_suggests_the_next_slice(self):
        self.assertIn("RESTART FROM: nothing in flight", self.out())
        (self.orch / "docs/roadmap").mkdir(parents=True)
        head = "| # | Change id | Goal | Depends on | Estimate (h) | Revised (h) | Status | Epic | Actual (h) |"
        (self.orch / "docs/roadmap/go-live.md").write_text("\n".join([
            "# Demo", "", "## Slices", "", head, "|" + "---|" * 9,
            "| 1 | add-x | g | – | 1–2 |  | done | bd-2 | 1 |",
            "| 2 | add-y | g | 3 | 1–2 |  | planned | bd-3 |  |",
            "| 3 | add-z | g | 1 | 1–2 |  | planned | bd-4 |  |", ""]))
        self.assertIn("RESTART FROM: /mra-grill add-z", self.out())

    def test_unknown_change_is_refused_and_nothing_is_written(self):
        self.change("proposal.md")
        done = self.run_status("ghost")
        self.assertEqual(done.returncode, 1)
        self.assertIn("ghost is not a change in flight", done.stderr)
        self.assertFalse((self.orch / ".mra-flow/bin/__pycache__").exists())
