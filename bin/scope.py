"""File scope of tickets: what each one declares, what it really changed, who holds a file.

A ticket "holds" its files until its work is in the base branch, so that a second
ticket does not start on the same files from an older base.
"""
import json
import os
import re
import subprocess

ACTIVE = ("started", "blocked", "review")
HEADER = re.compile(r"^\s*(?:[-*]\s+)?(?:\*\*)?(?:수정 파일|Files)(?:\*\*)?\s*:(?:\*\*)?\s*(.*)$")
NONE_WORDS = ("없음", "none")


class ScopeError(Exception):
    pass


def declared(notes):
    """Return the declared paths, [] for "none", or None when nothing is declared."""
    lines = (notes or "").splitlines()
    for index, line in enumerate(lines):
        match = HEADER.match(line)
        if not match:
            continue
        items = match.group(1).split(",")
        if not match.group(1).strip():
            items = []
            for following in lines[index + 1:]:
                bullet = re.match(r"^\s*[-*]\s+(.*)$", following)
                if not bullet:
                    break
                items.append(bullet.group(1))
        paths = [i.strip().strip("`").strip() for i in items]
        paths = [p[2:] if p.startswith("./") else p for p in paths if p]
        if len(paths) == 1 and paths[0].lower() in NONE_WORDS:
            return []
        for path in paths:
            if any(c in path for c in "*?[") or path.startswith(("/", "~")) or ".." in path.split("/"):
                raise ScopeError(f"use repository-relative files or directories, not: {path}")
        return paths or None
    return None


def covers(parent, path):
    # Case is ignored: macOS file systems usually do not distinguish it.
    parent, path = parent.rstrip("/").casefold(), path.rstrip("/").casefold()
    return path == parent or path.startswith(parent + "/")


def overlap(left, right):
    return sorted({a for a in left for b in right if covers(a, b) or covers(b, a)})


def git(cwd, *args):
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True)


def names(cwd, *args):
    result = git(cwd, *args)
    if result.returncode != 0:
        raise ScopeError(f"git {args[0]} failed: {result.stderr.strip()}")
    return [n for n in result.stdout.split("\0") if n]


def uncommitted(dispatch):
    worktree = (dispatch or {}).get("worktree")
    if not worktree or not os.path.isdir(worktree):
        return []
    entries = names(worktree, "status", "--porcelain", "-z", "--no-renames", "--untracked-files=all")
    return [entry[3:] for entry in entries]


def committed(repo, dispatch):
    if not dispatch or git(repo, "rev-parse", "-q", "--verify", "refs/heads/" + dispatch["branch"]).returncode:
        return []
    return names(repo, "diff", "--name-only", "-z", "--no-renames",
                 f"{dispatch['base_commit']}...{dispatch['branch']}")


def unmerged(repo, dispatch):
    """True while the branch holds work that the base branch does not have."""
    changed = committed(repo, dispatch)
    if not changed:
        return False
    branch, base = dispatch["branch"], dispatch["base"]
    if git(repo, "merge-base", "--is-ancestor", branch, base).returncode == 0:
        return False
    # A squash merge leaves no ancestry, but the base has the same content.
    return git(repo, "diff", "--quiet", base, branch, "--", *changed).returncode != 0


def touched(repo, task):
    dispatch = task.get("dispatch")
    return sorted(set(committed(repo, dispatch)) | set(uncommitted(dispatch)))


def holds(repo, task, archived=False):
    """Return the paths this ticket holds, or [] when it holds nothing.

    `archived` comes from the caller: a single ticket from tsk does not say it.
    An archived ticket keeps its old status, so only its work in git counts.
    """
    dispatch = task.get("dispatch")
    status = task["status"]
    running = not archived and status in ("started", "blocked")
    active = not archived and status in ACTIVE
    if not active and not (uncommitted(dispatch) or unmerged(repo, dispatch)):
        return []
    plan = declared(task.get("notes"))
    # While the work is running, an undeclared ticket may still touch anything.
    if plan is None and running:
        raise ScopeError(f"T{task['number']} is {status} without a 'Files:' (or '수정 파일:') line: cannot tell what it will change")
    return sorted(set(plan or []) | set(touched(repo, task)))


def run_json(*cmd):
    return json.loads(subprocess.check_output(cmd, text=True))


def task(number):
    data = run_json("tsk", "list", str(number).upper().lstrip("T"), "--json")
    return data[0] if isinstance(data, list) else data


def listed(repo, *flags):
    return {row["number"] for row in run_json("tsk", "list", "--all", *flags, "--json")
            if row.get("project") and os.path.realpath(row["project"]) == os.path.realpath(repo)}


def archived_numbers(repo):
    return listed(repo, "--archived")


def project_numbers(repo):
    """Every ticket of the project, archived ones included."""
    return sorted(listed(repo) | listed(repo, "--done") | archived_numbers(repo))


def conflicts(repo, number, paths):
    """List (ticket, status, shared paths) for other tickets that hold any of paths."""
    found = []
    archived = archived_numbers(repo)
    for other in project_numbers(repo):
        if other == number:
            continue
        info = task(other)
        shared = overlap(paths, holds(repo, info, other in archived))
        if shared:
            found.append((other, info["status"], shared))
    return found


def check(repo, info):
    """Problems with a ticket that has been worked on."""
    problems = []
    plan = declared(info.get("notes"))
    changed = touched(repo, info)
    if plan is None:
        problems.append("no 'Files:' (or '수정 파일:') line in the notes")
    else:
        outside = [c for c in changed if not any(covers(p, c) for p in plan)]
        if outside:
            problems.append("changed outside the declared files: " + ", ".join(outside))
    for other, status, shared in conflicts(repo, info["number"], changed):
        problems.append(f"T{other} ({status}, not merged) also holds: {', '.join(shared)}")
    return problems
