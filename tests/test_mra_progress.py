import json
import subprocess
import sys

from tests.support import REPO_ROOT, TmpTestCase

SCRIPT = REPO_ROOT / "payload" / "orchestrator" / ".mra-flow" / "bin" / "mra-progress"


def child(n, status="open", minutes=40, kind="task", **meta):
    data = {"id": f"bd-1.{n}", "status": status, "title": f"Task {n}", "issue_type": kind,
            "metadata": {"task": f"2.{n}", **meta} if kind == "task" else meta}
    if minutes is not None:
        data["estimated_minutes"] = minutes
    return data


class MraProgressTest(TmpTestCase):
    def run_script(self, children, *args):
        path = self.tmp / "children.json"
        path.write_text(json.dumps(children), encoding="utf-8")
        return subprocess.run([sys.executable, str(SCRIPT), "bd-1", "--change", "add-x",
                               "--session", "Opus 5.5", "--children-json", str(path), *args],
                              capture_output=True, text=True)

    def block(self, children, *args):
        done = self.run_script(children, *args)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout.rstrip("\n").split("\n")

    def fifteen(self):
        children = [child(i, "closed" if i <= 3 else "open") for i in range(1, 16)]
        children[3]["status"] = "in_progress"
        return children

    def test_block_in_flight(self):
        lines = self.block(self.fifteen(), "--task", "bd-1.4", "--stage", "spec review", "--pct", "65",
                           "--model", "Sonnet 5.5 (reviewer)")
        self.assertEqual(lines, [
            "Tasks done       [████▓░░ 3/15 ░░░░░░░] ~07h 35m left | mra-build add-x",
            "Current Task 2.4 [███████ 65% █░░░░░░░] ~00h 15m left | spec review | [bd-1.4] Task 4",
            "Model            Sonnet 5.5 (reviewer) · session Opus 5.5",
        ])

    def test_bars_are_always_twenty_cells_with_a_centred_label(self):
        for pct in range(0, 100, 5):
            lines = self.block(self.fifteen(), "--task", "bd-1.4", "--stage", "implementing", "--pct", str(pct))
            for line in lines[:2]:
                inside = line[line.index("[") + 1:line.index("]")]
                self.assertEqual(len(inside), 20, line)
            task_bar = lines[1][lines[1].index("[") + 1:lines[1].index("]")]
            label = f" {pct}% "
            self.assertEqual(task_bar.index(label), (20 - len(label)) // 2, task_bar)
            # full cells, label included, match the percentage
            full = round(20 * pct / 100)
            visible = task_bar[:7] + "x" * len(label) + task_bar[7 + len(label):] if len(label) == 5 else None
            if visible:
                self.assertEqual(sum(1 for i, c in enumerate(task_bar) if c == "█"),
                                 sum(1 for i in range(full) if not 7 <= i < 12), task_bar)

    def test_in_flight_cell_is_never_hidden_by_the_label(self):
        children = [child(i, "closed" if i <= 5 else "open") for i in range(1, 16)]
        lines = self.block(children, "--task", "bd-1.6", "--stage", "implementing", "--pct", "20")
        self.assertIn("▓", lines[0])
        self.assertIn(" 5/15 ", lines[0])

    def test_never_full_before_close(self):
        lines = self.block(self.fifteen(), "--task", "bd-1.4", "--stage", "quality review", "--pct", "100")
        self.assertIn(" 99% ", lines[1])

    def test_hours_left_two_digits_and_never_negative(self):
        children = [child(1, "in_progress", minutes=10), child(2, "closed")]
        lines = self.block(children, "--task", "bd-1.1", "--stage", "fixing review", "--pct", "90")
        self.assertIn("~00h 00m left | mra-build", lines[0])
        self.assertIn("~00h 00m left | fixing review", lines[1])

    def test_missing_estimate_counts_as_the_mean(self):
        children = [child(1, minutes=30), child(2, minutes=90), child(3, minutes=None)]
        self.assertIn("~03h 00m left", self.block(children)[0])

    def test_no_estimates_at_all(self):
        children = [child(1, minutes=None), child(2, minutes=None)]
        self.assertIn("~--h --m left", self.block(children)[0])

    def test_dropped_children_are_left_out(self):
        children = [child(1, "closed"), child(2, "closed", dropped="true"), child(3)]
        self.assertIn(" 1/2 ", self.block(children)[0])

    def test_idle_after_a_close_and_before_the_first_dispatch(self):
        children = [child(1, "closed"), child(2)]
        idle = self.block(children)
        self.assertEqual(idle[1], "Current Task – [░░░░░░░░ 0% ░░░░░░░░] ~--h --m left | idle")
        self.assertEqual(idle[2], "Model          session Opus 5.5")
        closed = self.block(children, "--task", "bd-1.1", "--stage", "closed", "--pct", "100")
        self.assertIn("[███████ 100% ███████] ~00h 00m left | closed | [bd-1.1] Task 1", closed[1])

    def test_a_bug_in_flight(self):
        children = [child(1, "closed"), child(9, "in_progress", kind="bug")]
        lines = self.block(children, "--task", "bd-1.9", "--stage", "implementing", "--pct", "30")
        self.assertTrue(lines[1].startswith("Current Bug "), lines[1])

    def test_unknown_task_is_refused(self):
        done = self.run_script([child(1)], "--task", "bd-9", "--pct", "10")
        self.assertEqual(done.returncode, 1)
        self.assertIn("not a child of the epic", done.stderr)
