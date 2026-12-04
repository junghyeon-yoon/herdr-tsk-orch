import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "bin"))
import plugin  # noqa: E402

MANIFEST = (ROOT / "herdr-plugin.toml").read_text()


def ids(section):
    return re.findall(r'^\[\[%s\]\]\nid = "([^"]+)"' % section, MANIFEST, re.M)


class ManifestTest(unittest.TestCase):
    def test_every_entry_has_an_action_a_pane_and_code(self):
        for found in (ids("actions"), ids("panes")):
            self.assertEqual(sorted(found), sorted(plugin.ENTRIES))
        self.assertEqual(sorted(plugin.UI), sorted(plugin.ENTRIES))
        self.assertIn(f'id = "{plugin.PLUGIN_ID}"', MANIFEST)

    def test_popup_passes_on_where_the_user_was(self):
        data = {"focused_pane_cwd": "/a b/proj", "workspace_id": "w1"}
        with mock.patch.dict(os.environ, {"HERDR_PLUGIN_CONTEXT_JSON": json.dumps(data), "HERDR_BIN_PATH": "h"}):
            command = plugin.popup_command("master")
        self.assertEqual(command[0], "h")
        self.assertIn("ORCH_CWD=/a b/proj", command)
        self.assertIn("ORCH_WORKSPACE=w1", command)


class SetupTest(unittest.TestCase):
    """A temporary HOME and a PATH without herdr: the live server is never touched."""

    def setUp(self):
        self.home = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.home)
        self.env = dict(os.environ, HOME=str(self.home), PATH="/usr/bin:/bin")
        self.env.pop("HERDR_PLUGIN_ID", None)
        self.env.pop("HERDR_CONFIG_PATH", None)
        self.herdr = self.home / ".config" / "herdr" / "config.toml"

    def orch(self, *args):
        result = subprocess.run([sys.executable, str(ROOT / "bin" / "orch"), *args], env=self.env,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_shortcuts_skip_bound_keys_and_are_repeatable(self):
        self.herdr.parent.mkdir(parents=True)
        self.herdr.write_text('[[keys.command]]\nkey = "prefix+m"\ntype = "popup"\ncommand = "mine"\n')
        self.orch("keys")
        first = self.herdr.read_text()
        self.orch("keys")
        self.assertEqual(self.herdr.read_text(), first)
        self.assertEqual(first.count('"prefix+m"'), 1)
        self.assertIn('command = "herdr-tsk-orch.status"', first)
        self.assertIn('command = "mine"', first)

    def test_setup_alone_leaves_the_herdr_config_alone(self):
        self.orch("setup")
        self.assertFalse(self.herdr.exists())

    def test_old_name_is_migrated(self):
        old = self.home / ".config" / "herdr-playbook"
        old.mkdir(parents=True)
        (old / "projects.json").write_text('{"/p": {"test": "t"}}')
        tsk = self.home / ".tsk" / "config.toml"
        tsk.parent.mkdir()
        tsk.write_text("# >>> herdr-playbook:agents >>>\n[agent.small]\ncommand = [\"old\"]\n# <<< herdr-playbook:agents <<<\n")
        self.orch("setup")
        self.assertTrue((self.home / ".config" / "herdr-tsk-orch" / "projects.json").exists())
        self.assertFalse(old.exists())
        text = tsk.read_text()
        self.assertEqual(text.count("[agent.small]"), 1)
        self.assertNotIn("herdr-playbook", text)


if __name__ == "__main__":
    unittest.main()
