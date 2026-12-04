import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ORCH = REPO / "bin" / "orch"

# Records each call as one JSON line, so a test can see exactly what reached tsk.
FAKE_TSK = """#!/usr/bin/env python3
import json, os, sys
with open(os.environ["FAKE_LOG"], "a") as log:
    log.write(json.dumps(sys.argv[1:]) + "\\n")
"""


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

    def settings(self, role, tool, tier):
        argv = self.argv(role, tool, tier)
        return argv[argv.index("--settings") + 1]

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

    def test_claude_worker_hands_back_only_through_orch(self):
        self.init()
        permissions = json.loads(self.settings("worker", "claude", "small"))["permissions"]
        self.assertIn("Bash(orch handback:*)", permissions["allow"])
        self.assertIn("Bash(tsk status:*)", permissions["deny"])
        self.assertFalse([r for r in permissions["allow"] if r.startswith("Bash(tsk status")])
        self.assertEqual([r for r in permissions["deny"] if r.startswith("Bash(tsk status")],
                         ["Bash(tsk status:*)"])

    def test_claude_reviewer_settings_are_unchanged(self):
        self.init()
        settings = json.loads(self.settings("reviewer", "claude", "standard"))
        expected = json.loads((REPO / "adapters" / "claude" / "reviewer.json").read_text())
        expected["permissions"]["allow"].append("Bash(make check:*)")
        self.assertEqual(settings, expected)
        self.assertNotIn("orch handback", json.dumps(settings))

    def test_claude_worker_runs_in_auto_and_reviewer_stays_read_only(self):
        self.init()
        worker = self.argv("worker", "claude", "small")
        self.assertEqual(worker[worker.index("--permission-mode") + 1], "auto")
        reviewer = self.argv("reviewer", "claude", "standard")
        self.assertEqual(reviewer[reviewer.index("--permission-mode") + 1], "dontAsk")

    def test_claude_worker_is_denied_push_merge_and_messages_to_other_sessions(self):
        self.init()
        deny = json.loads(self.settings("worker", "claude", "small"))["permissions"]["deny"]
        for rule in ("Bash(git push:*)", "Bash(git merge:*)", "Bash(gh pr merge:*)",
                     "Bash(gh pr create:*)", "Bash(orch notify:*)", "Bash(orch dispatch:*)",
                     "Bash(orch send:*)", "Bash(herdr agent prompt:*)"):
            self.assertIn(rule, deny)

    def test_compound_check_command_is_allowed_only_as_written(self):
        self.orch("setup")
        self.orch("init", str(self.repo), "--test", "make lint && sh check.sh")
        allow = json.loads(self.settings("worker", "claude", "small"))["permissions"]["allow"]
        self.assertEqual([r for r in allow if "check.sh" in r or "make" in r],
                         ["Bash(make lint && sh check.sh:*)"])

    def test_codex_trusts_only_an_initialised_project(self):
        self.init()
        argv = self.argv("worker", "codex", "standard")
        trust = next(a for a in argv if a.startswith("projects="))
        self.assertIn(f'"{self.repo}"={{trust_level="trusted"}}', trust)
        self.assertIn(f'"{self.worktree}"={{trust_level="trusted"}}', trust)
        self.assertIn('approvals_reviewer="auto_review"', argv)
        reviewer = self.argv("reviewer", "codex", "standard")
        self.assertNotIn('approvals_reviewer="auto_review"', reviewer)
        (self.home / ".config" / "herdr-tsk-orch" / "projects.json").write_text("{}")
        argv = self.argv("worker", "codex", "standard")
        self.assertFalse([a for a in argv if a.startswith("projects=")])

    def test_init_trusts_the_project_root_in_claude_state(self):
        state = self.home / ".claude.json"
        other = {"/elsewhere": {"hasTrustDialogAccepted": False, "keep": 1}}
        state.write_text(json.dumps({"numStartups": 3, "projects": dict(other)}))
        state.chmod(0o600)
        self.init()
        data = json.loads(state.read_text())
        self.assertEqual(data["numStartups"], 3)
        self.assertEqual(data["projects"]["/elsewhere"], other["/elsewhere"])
        self.assertIs(data["projects"][str(self.repo)]["hasTrustDialogAccepted"], True)
        self.assertNotIn(str(self.worktree), data["projects"])
        self.assertEqual(state.stat().st_mode & 0o777, 0o600)
        self.assertEqual(sorted(p.name for p in self.home.iterdir() if p.name.startswith(".claude")),
                         [".claude", ".claude.json"])

    def test_init_without_claude_state_creates_none(self):
        self.init()
        self.assertFalse((self.home / ".claude.json").exists())

    def test_print_changes_no_trust(self):
        self.init()
        state = self.home / ".claude.json"
        state.write_text("{}")
        self.argv("worker", "claude", "small")
        self.assertEqual(state.read_text(), "{}")

    def test_worker_prompt_names_orch_handback(self):
        self.init()
        text = self.config.read_text()
        self.assertIn("orch handback T{number} review", text)
        self.assertIn("orch handback T{number} blocked", text)
        self.assertIn("Never run `tsk status` yourself", text)

    def test_prompts_run_check_command_unsplit(self):
        self.init()
        self.assertIn("run that one in a single call, unsplit, as written", self.config.read_text())
        reviewer = (REPO / "templates" / "reviewer-prompt.txt").read_text()
        self.assertIn("which you run in one call as written", reviewer)


class HandbackTest(unittest.TestCase):
    """orch handback against a fake tsk that only records its arguments."""

    def setUp(self):
        self.home = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.home)
        bin_dir = self.home / "bin"
        bin_dir.mkdir()
        (bin_dir / "tsk").write_text(FAKE_TSK)
        (bin_dir / "tsk").chmod(0o755)
        self.log = self.home / "log"
        self.env = dict(os.environ, HOME=str(self.home), FAKE_LOG=str(self.log),
                        PATH=f"{bin_dir}{os.pathsep}{os.environ['PATH']}")

    def handback(self, *args):
        return subprocess.run([sys.executable, str(ORCH), "handback", *args], cwd=self.home,
                              env=self.env, text=True, capture_output=True)

    def calls(self):
        if not self.log.exists():
            return []
        return [json.loads(line) for line in self.log.read_text().splitlines()]

    def test_review_with_started_and_done_in_sentences(self):
        result = self.handback("T14", "review", "--on", "coordinator",
                               "--done", "보관된 started/blocked ticket 처리",
                               "--check", "the ticket was started", "--check", "work is done",
                               "--next", "-다음 단계")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.calls(), [[
            "status", "T14", "review", "--on=coordinator",
            "--done=보관된 started/blocked ticket 처리",
            "--check=the ticket was started", "--check=work is done", "--next=-다음 단계"]])

    def test_blocked_with_options(self):
        result = self.handback("15", "blocked", "--on=coordinator", "--why", "done 이후 started?",
                               "--needs", "결정", "--option", "A: done", "--option", "-B")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.calls(), [[
            "status", "T15", "blocked", "--on=coordinator", "--why=done 이후 started?",
            "--needs=결정", "--option=A: done", "--option=-B"]])

    def test_other_statuses_and_flags_never_reach_tsk(self):
        refused = [
            ("T1", "done"), ("T1", "started"), ("T1", "start"), ("T1", "open"), ("T1", "ready"),
            ("T1", "review", "--state-dir", "/x"), ("T1", "review", "--clean"),
            ("T1", "review", "--merge"), ("T1", "review", "--again"), ("T1", "review", "--force"),
            ("T1", "review", "--why", "x"), ("T1", "blocked", "--check", "x"),
            ("T1", "review", "-n", "x"), ("T1", "review", "--done"),
            ("T1", "review", "--done", "a", "--done", "b"), ("x1", "review"), ("--force", "review"),
            ("T1",),
        ]
        for args in refused:
            with self.subTest(args=args):
                result = self.handback(*args)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("refused", result.stderr)
        self.assertEqual(self.calls(), [])


# Lists the agents in FAKE_AGENTS and records prompts; FAKE_REFUSE makes them fail.
FAKE_HERDR = """#!/usr/bin/env python3
import json, os, sys
args = sys.argv[1:]
if args == ["agent", "list"]:
    names = os.environ.get("FAKE_AGENTS", "").split()
    print(json.dumps({"result": {"agents": [{"name": n} for n in names]}}))
else:
    with open(os.environ["FAKE_LOG"], "a") as log:
        log.write(json.dumps(args) + "\\n")
    if os.environ.get("FAKE_REFUSE"):
        sys.exit(os.environ["FAKE_REFUSE"])
"""


class NotifyTest(unittest.TestCase):
    """orch notify against a fake herdr, run from a worktree of an initialised project."""

    def setUp(self):
        self.home = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.home)
        bin_dir = self.home / "bin"
        bin_dir.mkdir()
        (bin_dir / "herdr").write_text(FAKE_HERDR)
        (bin_dir / "herdr").chmod(0o755)
        self.log = self.home / "log"
        self.env = dict(os.environ, HOME=str(self.home), FAKE_LOG=str(self.log), FAKE_AGENTS="chief",
                        PATH=f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
        self.env.pop("FAKE_REFUSE", None)
        self.repo = self.home / "proj"
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")
        self.git("-c", "user.name=t", "-c", "user.email=t@example.com",
                 "commit", "-q", "--allow-empty", "-m", "seed")
        self.worktree = self.home / "wt"
        self.git("worktree", "add", "-q", str(self.worktree), "-b", "task")
        self.initialise(self.repo)

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.repo, env=self.env, check=True)

    def initialise(self, *repos):
        path = self.home / ".config" / "herdr-tsk-orch" / "projects.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({str(r): {"test": "true"} for r in repos}))

    def notify(self, *args):
        return subprocess.run([sys.executable, str(ORCH), "notify", *args], cwd=self.worktree,
                              env=self.env, text=True, capture_output=True)

    def calls(self):
        if not self.log.exists():
            return []
        return [json.loads(line) for line in self.log.read_text().splitlines()]

    def test_sends_one_labelled_line_to_the_chief(self):
        result = self.notify("T12 needs a decision:\n  storage format")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "sent to chief\n")
        self.assertEqual(self.calls(), [[
            "agent", "prompt", "chief", "[from master proj] T12 needs a decision: storage format"]])

    def test_shared_directory_name_is_labelled_with_the_path(self):
        self.initialise(self.repo, self.home / "other" / "proj")
        self.notify("T1 is ready")
        self.assertEqual(self.calls()[0][3], f"[from master {self.repo}] T1 is ready")

    def test_without_a_chief_nothing_is_sent_and_nothing_fails(self):
        self.env["FAKE_AGENTS"] = "master-proj"
        result = self.notify("T1 is ready")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("not sent: chief is not running", result.stdout)
        self.assertEqual(self.calls(), [])

    def test_refusal_at_a_dialog_is_reported_without_failing(self):
        self.env["FAKE_REFUSE"] = "agent_blocked"
        result = self.notify("T1 is ready")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "not sent: agent_blocked\n")
        self.assertEqual(len(self.calls()), 1)

    def test_empty_message_or_unknown_project_is_refused(self):
        for args in ((), ("  ",), ("a", "b")):
            with self.subTest(args=args):
                self.assertNotEqual(self.notify(*args).returncode, 0)
        self.initialise()
        self.assertIn("not initialised", self.notify("T1 is ready").stderr)
        self.assertEqual(self.calls(), [])

    def test_claude_master_may_notify_without_asking(self):
        settings = json.loads((REPO / "adapters" / "claude" / "master.json").read_text())
        self.assertIn("Bash(orch notify:*)", settings["permissions"]["allow"])


if __name__ == "__main__":
    unittest.main()
