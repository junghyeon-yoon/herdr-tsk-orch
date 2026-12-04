import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ORCH = Path(__file__).resolve().parent.parent / "bin" / "orch"


class OrchTest(unittest.TestCase):
    """Run orch against a temporary HOME so real settings are never touched."""

    def setUp(self):
        self.home = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.home)
        self.env = dict(os.environ, HOME=str(self.home))
        self.repo = self.home / "proj"
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")
        self.git("-c", "user.name=t", "-c", "user.email=t@example.com",
                 "commit", "-q", "--allow-empty", "-m", "seed")
        self.worktree = self.home / "wt"
        self.git("worktree", "add", "-q", str(self.worktree), "-b", "task")
        self.config = self.home / ".tsk" / "config.toml"

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.repo, env=self.env, check=True)

    def orch(self, *args, cwd=None, ok=True):
        result = subprocess.run([sys.executable, str(ORCH), *args], cwd=cwd or self.repo,
                                env=self.env, text=True, capture_output=True)
        if ok:
            self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def init(self):
        self.orch("setup")
        self.orch("init", str(self.repo), "--test", "make check")

    def argv(self, role, tool, tier):
        return json.loads(self.orch("agent", role, tool, tier, "--print", "do it",
                                    cwd=self.worktree).stdout)

    def test_setup_is_idempotent_and_keeps_existing_profiles(self):
        self.config.parent.mkdir()
        self.config.write_text('[agent.small]\ncommand = ["mine"]\n')
        self.orch("setup")
        first = self.config.read_text()
        self.orch("setup")
        self.assertEqual(self.config.read_text(), first)
        self.assertEqual(first.count("[agent.small]"), 1)
        self.assertIn('command = ["mine"]', first)
        self.assertIn("[agent.codex-large]", first)

    def test_init_is_repeatable(self):
        self.init()
        self.orch("init", str(self.repo), "--test", "make test")
        text = self.config.read_text()
        self.assertEqual(text.count("[project."), 1)
        self.assertIn("make test", text)
        self.assertEqual((self.repo / "CLAUDE.md").read_text(), "@AGENTS.md\n")

    def test_init_updates_only_language_lines(self):
        agents = self.repo / "AGENTS.md"
        agents.write_text("## herdr/tsk 협업\n\n- tsk에 쓰는 내용의 언어: Korean\n- 건드리면 안 되는 곳: vendor/\n")
        self.init()
        self.orch("init", str(self.repo), "--test", "make check")
        text = agents.read_text()
        self.assertEqual(text.count("tsk ticket content language: Korean"), 1)
        self.assertEqual(text.count("English unless asked otherwise"), 1)
        self.assertNotIn("tsk에 쓰는", text)
        self.assertIn("vendor/", text)

    def test_new_section_is_added_once(self):
        self.init()
        self.orch("init", str(self.repo), "--test", "make check")
        text = (self.repo / "AGENTS.md").read_text()
        self.assertEqual(text.count("## herdr/tsk collaboration"), 1)

    def test_claude_worker_gets_project_test_command(self):
        self.init()
        argv = self.argv("worker", "default", "small")
        self.assertEqual(argv[0], "claude")
        self.assertEqual(argv[-1], "do it")
        settings = json.loads(argv[argv.index("--settings") + 1])
        self.assertIn("Bash(make check:*)", settings["permissions"]["allow"])

    def test_codex_worker_opens_only_needed_git_paths(self):
        self.init()
        argv = self.argv("worker", "codex", "standard")
        rules = next(a for a in argv if a.startswith("permissions.orch.filesystem="))
        common = self.repo / ".git"
        self.assertIn(f'"{common}/worktrees/wt"="write"', rules)
        self.assertIn(f'"{common}/objects"="write"', rules)
        self.assertNotIn(f'"{common}"="write"', rules)
        self.assertNotIn("hooks", rules)
        self.assertIn(f'"{self.home}/.tsk/config.toml"="read"', rules)

    def test_codex_reviewer_is_read_only_and_never_asks(self):
        self.init()
        argv = self.argv("reviewer", "codex", "standard")
        self.assertIn('permissions.orch.extends=":read-only"', argv)
        self.assertEqual(argv[argv.index("-a") + 1], "never")
        rules = next(a for a in argv if a.startswith("permissions.orch.filesystem="))
        self.assertIn(f'"{self.worktree}"="read"', rules)
        self.assertIn(f'"{self.home}/.tsk/worktrees"="read"', rules)

    def test_uninitialised_project_is_refused(self):
        self.orch("setup")
        result = self.orch("agent", "worker", "claude", "small", "--print",
                           cwd=self.worktree, ok=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("not initialised", result.stderr)


if __name__ == "__main__":
    unittest.main()
