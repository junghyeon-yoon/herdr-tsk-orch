"""herdr plugin entry points: an action opens a popup, the popup runs one task."""
import json
import os
import subprocess
from pathlib import Path

PLUGIN_ID = "herdr-tsk-orch"
ENTRIES = ("status", "master", "chief", "init", "setup", "doctor")


def context():
    try:
        return json.loads(os.environ.get("HERDR_PLUGIN_CONTEXT_JSON") or "{}")
    except ValueError:
        return {}


def popup_command(entry):
    """Open the popup, passing on where the user was when they invoked the action."""
    data = context()
    command = [os.environ.get("HERDR_BIN_PATH", "herdr"), "plugin", "pane", "open",
               "--plugin", PLUGIN_ID, "--entrypoint", entry, "--placement", "popup",
               "--width", "90%", "--height", "80%", "--focus"]
    for name, value in (("ORCH_CWD", data.get("focused_pane_cwd") or data.get("workspace_cwd")),
                        ("ORCH_WORKSPACE", data.get("workspace_id"))):
        if value:
            command += ["--env", f"{name}={value}"]
    return command


def ask(question, default=""):
    hint = f" [{default}]" if default else ""
    return input(f"{question}{hint}: ").strip() or default


def confirm(question):
    return ask(f"{question} (y/N)").lower() in ("y", "yes")


def target_directory():
    return Path(os.environ.get("ORCH_CWD") or os.getcwd())


def workspace():
    return os.environ.get("ORCH_WORKSPACE") or os.environ.get("HERDR_WORKSPACE_ID")


def run_ui(entry, orch):
    """Run one entry inside the popup and keep it open until the user has read it."""
    try:
        UI[entry](orch)
    except SystemExit as stop:
        if stop.code not in (None, 0):
            print(stop.code)
    except (KeyboardInterrupt, EOFError):
        return
    except Exception as error:  # a popup that vanishes would hide the reason
        print(f"error: {error}")
    try:
        input("\nPress Enter to close.")
    except (KeyboardInterrupt, EOFError):
        pass


def project_root(orch):
    directory = target_directory()
    try:
        return str(orch.git_paths(directory)[2].resolve())
    except subprocess.CalledProcessError:
        orch.die(f"{directory} is not in a git repository: focus a pane inside the project first")


def ui_init(orch):
    repo = project_root(orch)
    print(f"Project: {repo}")
    test = ask("Check command that workers run (e.g. make test)")
    if not test:
        orch.die("a check command is required")
    lang = ask("Language of tsk tickets", "ko")
    if confirm("Write AGENTS.md, CLAUDE.md and the tsk project settings?"):
        orch.cmd_init([repo, "--test", test, "--lang", lang])


def ui_master(orch):
    repo = project_root(orch)
    if repo not in orch.read_json(orch.PROJECTS_FILE, {}):
        print(f"{repo} is not initialised yet.")
        if not confirm("Initialise it now?"):
            return
        ui_init(orch)
    orch.cmd_master([repo])
    projects = orch.read_json(orch.PROJECTS_FILE, {})
    if repo in projects:
        subprocess.run(["herdr", "agent", "focus", orch.fleet.master_name(repo, projects)], capture_output=True)


def ui_chief(orch):
    orch.cmd_chief(["--cwd", str(target_directory())] + (["--workspace", workspace()] if workspace() else []))


def ui_setup(orch):
    tools = ask("Agent tools to set up", "claude,codex")
    default = ask("Default tool", tools.split(",")[0])
    command = ["sh", str(orch.REPO / "install.sh"), "--tools", tools, "--default-tool", default]
    subprocess.run(command + ["--dry-run"])
    if confirm("\nRun these steps? Missing tools are installed with Homebrew."):
        subprocess.run(command)


UI = {
    "status": lambda orch: orch.cmd_status([]),
    "doctor": lambda orch: orch.cmd_doctor([]),
    "init": ui_init,
    "master": ui_master,
    "chief": ui_chief,
    "setup": ui_setup,
}
