import sys
import unittest
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "bin"))
import fleet  # noqa: E402


class NameTest(unittest.TestCase):
    def test_names_are_valid_and_unique(self):
        projects = ["/a/My.App", "/b/api", "/c/api", "/d/" + "x" * 60, "/e/한글"]
        names = [fleet.master_name(p, projects) for p in projects]
        self.assertEqual(names[0], "master-my-app")
        self.assertEqual(len(set(names)), len(names))
        for name in names:
            self.assertRegex(name, r"^[a-z][a-z0-9_-]{0,31}$")

    def test_resolve_by_directory_name_or_refuse(self):
        projects = {"/a/app": {}, "/b/api": {}, "/c/api": {}}
        self.assertEqual(fleet.resolve("app", projects), "/a/app")
        for query in ("api", "nope"):
            with self.assertRaises(LookupError):
                fleet.resolve(query, projects)


class ReportTest(unittest.TestCase):
    # herdr and tsk are mocked: the report must not depend on a live session.
    def test_lists_what_needs_the_user(self):
        tasks = {
            1: {"status": "review", "title": "mine", "review": {"on": "you"}},
            2: {"status": "review", "title": "theirs", "review": {"on": "other:coordinator"}},
            3: {"status": "started", "title": "run", "dispatch": {"herdr_workspace_id": "w1"}},
        }
        live = [{"name": "master-app", "agent_status": "idle", "pane_id": "w0:p1"},
                {"workspace_id": "w1", "agent_status": "blocked", "pane_id": "w1:p1"}]
        with mock.patch.object(fleet.scope, "project_numbers", return_value=[1, 2, 3]), \
                mock.patch.object(fleet.scope, "archived_numbers", return_value=set()), \
                mock.patch.object(fleet.scope, "task", side_effect=tasks.get):
            text = "\n".join(fleet.report("/a/app", ["/a/app"], live))
        self.assertIn("master-app: idle", text)
        self.assertIn("review 2, started 1", text)
        self.assertIn("T1 review: mine", text)
        self.assertNotIn("theirs", text)
        self.assertIn("T3 pane w1:p1", text)

    def test_leaves_out_archived_tickets(self):
        tasks = {
            1: {"status": "open", "title": "kept"},
            2: {"status": "review", "title": "old review"},
            3: {"status": "started", "title": "old run", "dispatch": {"herdr_workspace_id": "w1"}},
        }
        live = [{"workspace_id": "w1", "agent_status": "blocked", "pane_id": "w1:p1"}]

        def tsk(*cmd):
            # Like real tsk: only the lists tell which tickets are archived.
            if cmd[2].isdigit():
                return [tasks[int(cmd[2])]]
            numbers = [2, 3] if "--archived" in cmd else [] if "--done" in cmd else [1]
            return [{"number": n, "project": "/a/app"} for n in numbers]

        with mock.patch.object(fleet.scope, "run_json", side_effect=tsk):
            text = "\n".join(fleet.report("/a/app", ["/a/app"], live))
        self.assertIn("tickets: open 1", text)
        self.assertNotIn("review", text)
        self.assertNotIn("NEEDS USER", text)


if __name__ == "__main__":
    unittest.main()
