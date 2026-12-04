import importlib.machinery
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
loader = importlib.machinery.SourceFileLoader("orch", str(Path(__file__).resolve().parent.parent / "bin" / "orch"))
orch = importlib.util.module_from_spec(importlib.util.spec_from_loader("orch", loader))
loader.exec_module(orch)


def result(code, text=""):
    return subprocess.CompletedProcess([], code, "", text)


class StartAgentTest(unittest.TestCase):
    # herdr is mocked: a real call would start an agent.
    def start(self, *results):
        with mock.patch.object(orch.subprocess, "run", side_effect=results) as run:
            orch.start_agent("n", "claude", "p", [], attempts=3, delay=0)
        return run.call_count

    def test_retries_while_the_pane_is_busy(self):
        self.assertEqual(self.start(result(1, "agent_pane_busy"), result(0)), 2)

    def test_gives_up_after_the_attempts(self):
        with self.assertRaises(RuntimeError):
            self.start(*[result(1, "agent_pane_busy")] * 3)

    def test_other_errors_are_not_retried(self):
        with self.assertRaisesRegex(RuntimeError, "agent_not_ready"):
            self.start(result(1, "agent_not_ready"), result(0))


class MasterArgsTest(unittest.TestCase):
    """Masters and the chief: auto mode, with push, merge and `done` left to ask."""
    ENV = {"models": {"claude": {"standard": "m"}, "codex": {"standard": "c"}}}

    def test_claude_master_runs_in_auto_and_asks_before_reserved_actions(self):
        argv = orch.master_args(self.ENV, "claude", "standard", "/p")
        self.assertEqual(argv[argv.index("--permission-mode") + 1], "auto")
        permissions = json.loads(argv[argv.index("--settings") + 1])["permissions"]
        for rule in ("Bash(git push:*)", "Bash(git merge:*)", "Bash(gh pr merge:*)",
                     "Bash(tsk status * done*)"):
            self.assertIn(rule, permissions["ask"])
        self.assertNotIn("deny", permissions)
        self.assertIn("Bash(orch notify:*)", permissions["allow"])

    def test_codex_master_trusts_only_the_given_project(self):
        argv = orch.master_args(self.ENV, "codex", "standard", "/p")
        self.assertIn('projects={"/p"={trust_level="trusted"}}', argv)
        self.assertIn('approvals_reviewer="auto_review"', argv)
        argv = orch.master_args(self.ENV, "codex", "standard")
        self.assertFalse([a for a in argv if a.startswith("projects=")])


if __name__ == "__main__":
    unittest.main()
