import importlib.machinery
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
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

    def test_codex_master_trusts_only_the_given_project_and_keeps_its_approvals(self):
        argv = orch.master_args(self.ENV, "codex", "standard", "/p")
        self.assertEqual(argv, ["-m", "c", "-c", 'projects={"/p"={trust_level="trusted"}}'])
        self.assertFalse([a for a in argv if "approvals_reviewer" in a])
        self.assertEqual(orch.master_args(self.ENV, "codex", "standard"), ["-m", "c"])


class TrustClaudeTest(unittest.TestCase):
    """trust_claude against a fake HOME: the real ~/.claude.json is never read."""

    def setUp(self):
        self.home = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.home)
        patcher = mock.patch.object(orch, "HOME", self.home)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.original = json.dumps({"projects": {"/other": {"keep": 1}}})

    def write(self, path):
        path.write_text(self.original)
        path.chmod(0o640)

    def leftovers(self, *dirs):
        return [p.name for d in dirs for p in d.iterdir() if ".orch-" in p.name]

    def test_a_symlink_stays_and_its_target_is_updated(self):
        real_dir = self.home / "dotfiles"
        real_dir.mkdir()
        real = real_dir / "claude.json"
        self.write(real)
        link = self.home / ".claude.json"
        link.symlink_to(real)
        orch.trust_claude("/p")
        self.assertTrue(link.is_symlink())
        self.assertEqual(os.readlink(link), str(real))
        data = json.loads(real.read_text())
        self.assertIs(data["projects"]["/p"]["hasTrustDialogAccepted"], True)
        self.assertEqual(data["projects"]["/other"], {"keep": 1})
        self.assertEqual(real.stat().st_mode & 0o777, 0o640)
        self.assertEqual(self.leftovers(self.home, real_dir), [])

    def test_a_failed_write_leaves_the_file_and_no_copy(self):
        state = self.home / ".claude.json"
        self.write(state)
        modes = []

        def copymode(source, target):
            modes.append(os.stat(target).st_mode & 0o777)
            raise OSError("disk full")

        with mock.patch.object(orch.shutil, "copymode", side_effect=copymode):
            orch.trust_claude("/p")
        self.assertEqual(modes, [0o600])  # private before anything was written to it
        self.assertEqual(state.read_text(), self.original)
        self.assertEqual(self.leftovers(self.home), [])

    def test_a_failed_rename_leaves_no_copy(self):
        state = self.home / ".claude.json"
        self.write(state)
        with mock.patch.object(orch.os, "replace", side_effect=OSError("busy")):
            orch.trust_claude("/p")
        self.assertEqual(state.read_text(), self.original)
        self.assertEqual(self.leftovers(self.home), [])

    def test_a_copy_that_already_exists_is_not_touched(self):
        state = self.home / ".claude.json"
        self.write(state)
        other = self.home / f".claude.json.orch-{os.getpid()}"
        other.write_text("someone else's")
        orch.trust_claude("/p")
        self.assertEqual(other.read_text(), "someone else's")
        self.assertEqual(state.read_text(), self.original)

    def test_an_unknown_error_still_removes_the_copy(self):
        state = self.home / ".claude.json"
        self.write(state)
        with mock.patch.object(orch.os, "replace", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                orch.trust_claude("/p")
        self.assertEqual(self.leftovers(self.home), [])


if __name__ == "__main__":
    unittest.main()
