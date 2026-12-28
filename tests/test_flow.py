import os, subprocess, sys, tempfile, unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

FLOW = str(Path(__file__).resolve().parents[1] / "flow" / "flow.py")
DAY = "2027-01-15"


def run(root, *args):
    env = dict(os.environ, FLOW_TODAY=DAY)
    return subprocess.run([sys.executable, FLOW, "--root", str(root), *args], capture_output=True, text=True, env=env)


class FlowTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.drafts = self.root / "coverage" / "invoices" / "drafts"
        self.drafts.mkdir(parents=True)

    def tearDown(self):
        self.tmp.cleanup()

    def plan(self):
        (self.root / "coverage" / "invoices" / "coverage-plan.md").write_text(f"- Last verified: {DAY} @ `abc`\n")

    def to_step(self, n):
        run(self.root, "start", "--scope", "invoices")
        run(self.root, "done", "1", "--scope", "invoices", "--result", "picked")
        if n >= 3:
            self.plan()
            run(self.root, "done", "2", "--scope", "invoices", "--result", "plan")

    def test_step_closes_only_when_output_exists(self):
        self.to_step(2)
        r = run(self.root, "done", "2", "--scope", "invoices", "--result", "plan updated")
        self.assertEqual(r.returncode, 2)
        self.assertIn("Last verified", r.stderr)
        self.plan()
        self.assertEqual(run(self.root, "done", "2", "--scope", "invoices", "--result", "ok").returncode, 0)

    def test_gates_cannot_be_skipped(self):
        self.to_step(3)
        r = run(self.root, "skip", "3", "--scope", "invoices", "--reason", "in a hurry")
        self.assertEqual(r.returncode, 2)
        self.assertEqual(run(self.root, "done", "3", "--scope", "invoices", "--result", "x").returncode, 2)

    def test_approval_is_stored_as_a_quote(self):
        self.to_step(3)
        r = run(self.root, "approve", "3", "--scope", "invoices", "--quote", "yes, write A1 and A3")
        self.assertIn("yes, write A1 and A3", r.stdout)
        self.assertEqual(run(self.root, "done", "3", "--scope", "invoices", "--result", "approved").returncode, 0)

    def test_held_draft_cannot_be_approved_until_released(self):
        self.to_step(3)
        run(self.root, "approve", "3", "--scope", "invoices", "--quote", "ok")
        run(self.root, "done", "3", "--scope", "invoices", "--result", "approved")
        name = f"{DAY}-P1-export.md"
        (self.drafts / name).write_text("1. click → ok [unverifiable]\n")
        run(self.root, "done", "4", "--scope", "invoices", "--result", "1 draft")
        run(self.root, "done", "5", "--scope", "invoices", "--result", "checked")
        r = run(self.root, "approve", "6", "--scope", "invoices", "--quote", "push it", "--files", name)
        self.assertEqual(r.returncode, 2)
        run(self.root, "release", "--scope", "invoices", "--file", name, "--quote", "data cannot be set up, push anyway")
        r = run(self.root, "approve", "6", "--scope", "invoices", "--quote", "push it", "--files", name)
        self.assertEqual(r.returncode, 0)

    def test_failed_step_blocks_the_environment_check(self):
        self.to_step(3)
        run(self.root, "approve", "3", "--scope", "invoices", "--quote", "ok")
        run(self.root, "done", "3", "--scope", "invoices", "--result", "approved")
        (self.drafts / f"{DAY}-P1-a.md").write_text("1. click → ok [fail]\n")
        run(self.root, "done", "4", "--scope", "invoices", "--result", "1 draft")
        self.assertEqual(run(self.root, "done", "5", "--scope", "invoices", "--result", "x").returncode, 2)

    def test_parallel_sessions_keep_their_own_state(self):
        scopes = [f"scope-{i}" for i in range(24)]
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(lambda s: run(self.root, "start", "--scope", s), scopes))
        for s in scopes:
            self.assertEqual(run(self.root, "status", "--scope", s).returncode, 0, s)


if __name__ == "__main__":
    unittest.main()
