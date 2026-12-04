# Verification status

## Verified (macOS, herdr 0.9.5, tsk 0.14.1, Claude Code 2.1.332)

- 33 unit tests: Python 3.14 and the macOS system 3.9 (67 as of the auto mode change)
- `install.sh --tools claude`: running it twice gives the same result and keeps existing tsk profiles.
  Run on a machine that already had the tools.
- New repository: `orch init` → two `tsk dispatch` → `orch watch` → `orch review` → hand over to the user.
  Completed with no permission prompt other than folder trust.
- A new Claude session ran `/orchestrate`, produced a ticket breakdown and stopped before registering.
  (Headless, `dontAsk` mode, so it could not run shell commands.)

## Verified (Codex CLI 0.174.0, `codex sandbox`, not logged in)

| Role | Action | Result |
|---|---|---|
| worker | Edit and commit in its own worktree, `tsk list` | Allowed |
| worker | Write `~/.tsk/config.toml`, launcher scripts, other worktrees, the main checkout, git hooks, playbook settings | Blocked |
| reviewer | `tsk list`, run tests | Allowed |
| reviewer | Write the worktree, commit | Blocked |

## File ownership check (0.2.0)

| Test | Method | Result |
|---|---|---|
| Same file as an unmerged `review` ticket | Real tsk | Refused |
| No files declaration | Real tsk | Refused |
| `--after` predecessor not finished | Real tsk | Refused |
| Non-overlapping files | Real tsk, Claude `small` | Dispatched |
| A file outside the declaration is needed | Real Claude worker | Did not edit it, went `blocked`; after the answer changed only declared files |
| Release after merge and squash merge, uncommitted changes, undeclared changes | Real git, fake tsk (unit tests) | Passed |

Not verified: release after a merge with real tsk, running an `--after` ticket after the merge, and
whether a Codex worker respects the declaration.

## Language rules (0.3.0)

One real Claude `small` worker and reviewer: the ticket's review report and checks were Korean; the
worker's session output, `tsk reply` and the reviewer verdict were English. An English instruction sent
with `--send` was answered in English.

## Project masters and chief (0.4.0)

Real herdr and Claude: `orch status`, `orch send` refused for a master that was not running,
`orch master` opening a master in an existing workspace, no duplicate start, and a Korean report to an
English instruction sent with `orch send`. The first trial reported in English, so the language rule was
fixed.

Not verified: creating a workspace for a project that has none, two
project masters at once, a Codex master, and handling of a master's trust dialog.

## Auto mode and folder trust (unreleased)

Verified by unit tests only (fake HOME): the Claude worker, master and chief launch with
`--permission-mode auto` and the reviewer with `dontAsk`; worker deny and master ask rules; `orch init`
sets only `projects.<repo root>.hasTrustDialogAccepted` in `~/.claude.json`, keeps every other value and
the file mode, and creates no file when there is none; its temporary copy is `0600` before anything is
written and is removed on failure; a symlinked file is updated through the link, which stays; `--print`
changes nothing; Codex gets the trust override only for an initialised project, and only the Codex
worker gets `approvals_reviewer="auto_review"` (master and chief do not).

Earlier manual checks (Claude Code 2.1.332, fake commands): deny and ask rules still apply in auto mode;
`x push`, `env x push` and `/abs/x push` were caught by `Bash(x push:*)`; `x -C . push` and
`sh -c 'x push'` ran without a prompt.

Not verified: a real worker, master or chief started in auto mode through herdr (including whether the
first start in auto mode shows a confirmation); that a new repo root trusted by `orch init` opens without
the trust dialog; anything with Codex.

## herdr plugin (0.5.0)

With `herdr plugin link`: herdr accepted the manifest (6 actions, 6 panes). The `setup`, `status`, `doctor`,
`master`, `chief` and `init` pane entries ran in split panes. `setup` moved the old config folder, added
three shortcuts and passed `herdr config check`. `setup` was run with `claude` only on a machine that
already had the tools. A new chief session reported in Korean.

Not verified: invoking an action from a shortcut and the popup it opens, `prefix+u`/`m`/`shift+m` key
presses, creating a project from `init` in the popup, Linux.

## Not verified

- Dispatch, reporting, approval dialogs and review with a logged-in Codex agent
- The Codex model IDs in `config/env.example.json`
- Installation on a machine with nothing installed, `brew install --cask codex`, the tap trust step
- Linux, Windows
- Sending work back on `REVIEW CHANGES`
- Steps after ticket registration in a new master session
