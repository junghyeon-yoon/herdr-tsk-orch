"""Project masters: one per herdr workspace, watched and instructed by a chief session."""
import hashlib
import os
import re
from pathlib import Path

import scope

NEEDS_USER = ("review", "blocked")


def slug(path):
    return re.sub(r"[^a-z0-9_-]+", "-", Path(path).name.lower()).strip("-_") or "project"


def master_name(project, projects):
    """A herdr agent name: at most 32 characters, unique per project."""
    base = slug(project)
    clash = sum(1 for other in projects if slug(other)[:25] == base[:25]) > 1
    if clash:
        return f"master-{base[:20]}-{hashlib.sha1(project.encode()).hexdigest()[:4]}"
    return f"master-{base[:25]}"


def resolve(query, projects):
    """Find an initialised project by path or directory name."""
    path = os.path.realpath(os.path.expanduser(query))
    if path in projects:
        return path
    matches = [p for p in projects if Path(p).name == query]
    if len(matches) != 1:
        known = ", ".join(sorted(Path(p).name for p in projects)) or "none"
        raise LookupError(f"unknown or ambiguous project: {query} (initialised: {known})")
    return matches[0]


def herdr(*args):
    return scope.run_json("herdr", *args)["result"]


def agents():
    return herdr("agent", "list")["agents"]


def workspace_of(project):
    """The workspace opened on the main checkout, if there is one."""
    for space in herdr("workspace", "list")["workspaces"]:
        tree = space.get("worktree") or {}
        path = tree.get("checkout_path")
        if path and not tree.get("is_linked_worktree") and os.path.realpath(path) == project:
            return space["workspace_id"]
    return None


def open_pane(project):
    """A new shell pane for a master, in the project's workspace."""
    space = workspace_of(project)
    if space:
        made = herdr("tab", "create", "--workspace", space, "--cwd", project, "--label", "master", "--no-focus")
    else:
        made = herdr("workspace", "create", "--cwd", project, "--label", Path(project).name, "--no-focus")
    return made["root_pane"]["pane_id"]


def waits_for_user(info):
    record = info.get("review") if info["status"] == "review" else info.get("block")
    return (record or {}).get("on", "you") == "you"


def report(project, projects, live):
    """Lines describing one project: master, tickets, and what needs the user."""
    name = master_name(project, projects)
    master = next((a for a in live if a.get("name") == name), None)
    state = f"{master['agent_status']} ({master['pane_id']})" if master else "not running"
    lines = [f"== {Path(project).name}  {project}", f"   {name}: {state}"]
    counts, attention = {}, []
    archived = scope.archived_numbers(project)
    for number in scope.project_numbers(project):
        if number in archived:
            continue
        info = scope.task(number)
        status = info["status"]
        counts[status] = counts.get(status, 0) + 1
        space = (info.get("dispatch") or {}).get("herdr_workspace_id")
        if status in scope.ACTIVE and space:
            for agent in live:
                if agent.get("workspace_id") == space and agent.get("agent_status") == "blocked":
                    attention.append(f"T{number} pane {agent['pane_id']} waits at a dialog")
        if status in NEEDS_USER and waits_for_user(info):
            attention.append(f"T{number} {status}: {info['title']}")
    if master and master["agent_status"] == "blocked":
        attention.insert(0, f"{name} waits at a dialog")
    summary = ", ".join(f"{k} {v}" for k, v in sorted(counts.items())) or "no tickets"
    lines.append(f"   tickets: {summary}")
    lines += [f"   NEEDS USER  {item}" for item in attention]
    return lines
