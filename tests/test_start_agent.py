import importlib.machinery
import importlib.util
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


if __name__ == "__main__":
    unittest.main()
