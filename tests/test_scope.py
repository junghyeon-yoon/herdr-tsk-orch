import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "bin"))
import scope  # noqa: E402

FAKE_TSK = """#!/usr/bin/env python3
import json, os, sys
tasks = json.load(open(os.environ["FAKE_TASKS"]))
args = sys.argv[1:]
if args[0] == "dispatch":
    open(os.environ["FAKE_LOG"], "a").write(args[1] + "\\n")
elif args[1].isdigit():
    # Like real tsk, a single ticket does not say whether it is archived.
    print(json.dumps([{k: v for k, v in t.items() if k != "archived"}
                      for t in tasks if t["number"] == int(args[1])]))
elif "--archived" in args:
    print(json.dumps([t for t in tasks if t.get("archived")]))
else:
    done = "--done" in args
    print(json.dumps([t for t in tasks if not t.get("archived") and (t["status"] == "done") == done]))
"""


class DeclaredTest(unittest.TestCase):
    def test_inline_and_bullets(self):
        self.assertEqual(scope.declared("수정 파일: `a.py`, ./tests/t.py"), ["a.py", "tests/t.py"])
        self.assertEqual(scope.declared("**Files**:\n- src/\n- b.py\n\n- not this"), ["src/", "b.py"])

    def test_missing_and_none(self):
        self.assertIsNone(scope.declared("요청: x"))
        self.assertIsNone(scope.declared("수정 파일:\n"))
        self.assertEqual(scope.declared("수정 파일: 없음"), [])

    def test_wildcards_and_outside_paths_are_refused(self):
        for bad in ("src/*.py", "/etc/x", "../x"):
            with self.assertRaises(scope.ScopeError):
                scope.declared(f"Files: {bad}")

    def test_overlap(self):
        self.assertEqual(scope.overlap(["src/"], ["src/a.py"]), ["src/"])
        self.assertEqual(scope.overlap(["A.py"], ["a.py"]), ["A.py"])
        self.assertEqual(scope.overlap(["src/a.py"], ["src/a.py.bak", "src2/a.py"]), [])


class DispatchTest(unittest.TestCase):
    """Real git, fake tsk."""

    def setUp(self):
        self.home = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.home)
        self.repo = self.home / "proj"
        self.repo.mkdir()
        bin_dir = self.home / "bin"
        bin_dir.mkdir()
        (bin_dir / "tsk").write_text(FAKE_TSK)
        (bin_dir / "tsk").chmod(0o755)
        self.env = dict(os.environ, HOME=str(self.home), PATH=f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
                        FAKE_TASKS=str(self.home / "tasks.json"), FAKE_LOG=str(self.home / "log"),
                        GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com",
                        GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.com")
        self.git("init", "-q", "-b", "main")
        self.write("a.py", "1\n")
        self.git("add", "-A")
        self.git("commit", "-qm", "seed")

    def git(self, *args, cwd=None):
        return subprocess.run(["git", *args], cwd=cwd or self.repo, env=self.env, check=True,
                              capture_output=True, text=True).stdout.strip()

    def write(self, name, text, root=None):
        ((root or self.repo) / name).write_text(text)

    def task(self, number, status, files=None, dispatch=None, after=()):
        notes = "요청: x" if files is None else f"수정 파일: {files}"
        return {"number": number, "status": status, "project": str(self.repo), "notes": notes,
                "dispatch": dispatch, "after": list(after)}

    def worked(self, branch, name, commit=True):
        """A dispatched worktree that changed one file."""
        base = self.git("rev-parse", "main")
        worktree = self.home / branch
        self.git("worktree", "add", "-q", str(worktree), "-b", branch, "main")
        self.write(name, "changed\n", worktree)
        if commit:
            self.git("add", "-A", cwd=worktree)
            self.git("commit", "-qm", branch, cwd=worktree)
        return {"branch": branch, "base": "main", "base_commit": base, "worktree": str(worktree)}

    def orch(self, command, number, *tasks):
        Path(self.env["FAKE_TASKS"]).write_text(json.dumps(list(tasks)))
        return subprocess.run([sys.executable, str(ROOT / "bin" / "orch"), command, f"T{number}"],
                              env=self.env, capture_output=True, text=True)

    def assertRefused(self, result, *words):
        self.assertNotEqual(result.returncode, 0, result.stdout)
        for word in words:
            self.assertIn(word, result.stderr)
        self.assertFalse(Path(self.env["FAKE_LOG"]).exists(), "tsk dispatch must not run")

    def assertDispatched(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(Path(self.env["FAKE_LOG"]).exists())

    def test_needs_a_declaration(self):
        self.assertRefused(self.orch("dispatch", 2, self.task(2, "open")), "수정 파일")

    def test_running_ticket_holds_its_declared_files(self):
        result = self.orch("dispatch", 2, self.task(1, "started", "a.py"), self.task(2, "open", "a.py"))
        self.assertRefused(result, "a.py", "T1")

    def test_different_files_run_together(self):
        self.assertDispatched(self.orch("dispatch", 2, self.task(1, "started", "a.py"),
                                        self.task(2, "open", "b.py")))

    def test_undeclared_running_ticket_blocks(self):
        result = self.orch("dispatch", 2, self.task(1, "started"), self.task(2, "open", "b.py"))
        self.assertRefused(result, "T1")

    def test_after_must_be_done(self):
        waiting = self.task(2, "open", "b.py", after=[{"task": 1, "done": False}])
        self.assertRefused(self.orch("dispatch", 2, waiting), "after T1")

    def test_uncommitted_change_is_held(self):
        work = self.worked("t1", "extra.py", commit=False)
        result = self.orch("dispatch", 2, self.task(1, "review", "a.py", work),
                           self.task(2, "open", "extra.py"))
        self.assertRefused(result, "extra.py")

    def test_done_but_unmerged_still_holds_until_merged(self):
        work = self.worked("t1", "a.py")
        tasks = (self.task(1, "done", "a.py", work), self.task(2, "open", "a.py"))
        self.assertRefused(self.orch("dispatch", 2, *tasks), "T1 (done")
        self.git("merge", "-q", "--no-ff", "-m", "merge", "t1")
        self.assertDispatched(self.orch("dispatch", 2, *tasks))

    def test_squash_merge_releases(self):
        work = self.worked("t1", "a.py")
        self.git("merge", "-q", "--squash", "t1")
        self.git("commit", "-qm", "squashed")
        self.assertDispatched(self.orch("dispatch", 2, self.task(1, "done", "a.py", work),
                                        self.task(2, "open", "a.py")))

    def archived(self, *args, **kwargs):
        return dict(self.task(*args, **kwargs), archived="archived")

    def cleaned(self, branch, name):
        """A dispatched ticket whose worktree and branch were removed."""
        work = self.worked(branch, name)
        self.git("worktree", "remove", "--force", work["worktree"])
        self.git("branch", "-qD", branch)
        return work

    def test_archived_without_branch_or_worktree_holds_nothing(self):
        for number, status in enumerate(("open", "ready", "started", "blocked", "review", "done"), 3):
            with self.subTest(status=status):
                work = self.cleaned(f"t{number}", "a.py")
                self.assertDispatched(self.orch("dispatch", 2, self.archived(number, status, "a.py", work),
                                                self.task(2, "open", "a.py")))
                Path(self.env["FAKE_LOG"]).unlink()

    def test_archived_never_dispatched_or_undeclared_holds_nothing(self):
        self.assertDispatched(self.orch("dispatch", 2, self.archived(1, "review", "a.py"),
                                        self.archived(3, "started"), self.task(2, "open", "a.py")))

    def test_archived_with_unmerged_commit_still_holds_until_merged(self):
        work = self.worked("t1", "extra.py")
        self.git("worktree", "remove", work["worktree"])
        tasks = (self.archived(1, "review", "a.py", work), self.task(2, "open", "extra.py"))
        self.assertRefused(self.orch("dispatch", 2, *tasks), "T1 (review", "extra.py")
        self.git("merge", "-q", "--no-ff", "-m", "merge", "t1")
        self.assertDispatched(self.orch("dispatch", 2, *tasks))

    def test_archived_with_uncommitted_change_still_holds(self):
        work = self.worked("t1", "extra.py", commit=False)
        for status in ("open", "started"):
            with self.subTest(status=status):
                result = self.orch("dispatch", 2, self.archived(1, status, "a.py", work),
                                   self.task(2, "open", "extra.py"))
                self.assertRefused(result, f"T1 ({status}", "extra.py")

    def test_archived_undeclared_running_status_holds_only_its_work_in_git(self):
        works = {"uncommitted": self.worked("t1", "extra.py", commit=False),
                 "unmerged": self.worked("t3", "other.py")}
        changed = {"uncommitted": "extra.py", "unmerged": "other.py"}
        for status in ("started", "blocked"):
            for kind, work in works.items():
                with self.subTest(status=status, work=kind):
                    old = self.archived(1, status, dispatch=work)
                    result = self.orch("dispatch", 2, old, self.task(2, "open", changed[kind]))
                    self.assertRefused(result, f"T1 ({status}", changed[kind])
                    self.assertDispatched(self.orch("dispatch", 2, old, self.task(2, "open", "b.py")))
                    Path(self.env["FAKE_LOG"]).unlink()

    def test_check_reports_an_archived_ticket_that_still_holds(self):
        one = self.task(1, "review", "a.py", self.worked("t1", "a.py"))
        two = self.archived(2, "review", "a.py", self.worked("t2", "a.py"))
        result = self.orch("check", 1, one, two)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("T2 (review, not merged) also holds: a.py", result.stdout)

    def test_check_reports_undeclared_changes_and_overlap(self):
        one = self.task(1, "review", "b.py", self.worked("t1", "a.py"))
        two = self.task(2, "review", "a.py", self.worked("t2", "a.py"))
        result = self.orch("check", 1, one, two)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("outside the declared files: a.py", result.stdout)
        self.assertIn("T2 (review, not merged) also holds: a.py", result.stdout)

    def test_check_passes_within_scope(self):
        one = self.task(1, "review", "a.py", self.worked("t1", "a.py"))
        self.assertEqual(self.orch("check", 1, one).returncode, 0)


if __name__ == "__main__":
    unittest.main()
