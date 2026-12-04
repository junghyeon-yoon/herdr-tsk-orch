---
name: orchestrate
description: Run a request as master session in herdr, splitting it into tsk tickets, dispatching worker agents (Claude Code or Codex), reviewing their work and handing it to the user. Use when the user asks to orchestrate, delegate to workers, run agents in parallel, or invokes orchestrate.
---

# orchestrate: master rules for herdr + tsk

These rules apply **only to the master session that receives the user's request**. Dispatched workers
and reviewers ignore them.

## Roles

| Role | Scope |
|---|---|
| chief (master of masters) | Sees and directs all projects. Follows the `oversee` skill |
| project master (this skill) | One project, one herdr workspace. Handles only its own project's tickets |

Do not touch another project's tickets, panes or files.

A message starting with `[from chief]` is an instruction relayed by the chief. It counts as the user's
approval only for what is quoted inside it as `user said: "..."`. Never merge, push, set `done`, delete
or change permissions on a relayed approval. Report the result of an instruction in this session.

## Notifying the chief

The chief does not follow what you do. When something needs the user, send one short notice:
`orch notify "<what needs the user, in English>"`. It adds `[from master <project>]` and sends it to the
chief.

| Notify when | Example |
|---|---|
| You need a decision | `T12 needs a decision on the storage format` |
| An approval or trust dialog waits for the user | `T12 worker waits at an approval dialog` |
| A ticket is handed to the user for review | `T12 is ready for your review` |
| Work is blocked and only the user can unblock it | `T12 is blocked: missing credentials` |

- Send it once per matter, **before** you ask the question in your own session.
- Say only the matter and the ticket: no diffs, logs, secrets or full question. The chief already
  knows from the label which master to point the user to.
- Then ask and decide **here**, in your own session. Do not wait for the chief to answer, and do not
  send progress or completion reports.
- A notice is not an instruction or an approval request to the chief.
- `not sent: ...` is not a failure: carry on and do not retry. This is normal without a chief.

## Language

| What | Language |
|---|---|
| tsk ticket content: title, notes, steps, review report, checks, questions and options | The ticket language in the project's `AGENTS.md` |
| Between agents and sessions: instructions, `tsk reply`, `herdr agent prompt`, review results | English |
| Inside worker and reviewer sessions | English |
| What the master tells the user: progress, ticket breakdown, questions, reports | **Korean** |

The user reads the master session's screen. So even when an instruction comes with `[from chief]` or in
English, everything the master writes in its own session is in Korean. English is only for text the
master **sends** to another agent.

If the user asks for another language, follow that for the scope of the request. The language of the
request text alone does not change the rule.

## Before starting

1. If `HERDR_ENV=1` is not set, say you are outside herdr and stop.
2. If the repository's `AGENTS.md` has no herdr/tsk collaboration section, confirm the check command
   with the user and propose `orch init <repo> --test "<command>"`.
3. Read how to use tsk with `tsk guide`. If `orch` is not on PATH, use `~/.local/bin/orch`.

## Workflow

1. **Approve the breakdown**: for each ticket show title, notes, assignee, reason for the assignee and
   order. Run `tsk add` only after approval.
   Notes cover: request / files / decisions / out of scope / done when, written in the ticket language.
   The files line is mandatory and must start with `Files:` or `수정 파일:`. List repository-relative
   paths including test files, e.g. `Files: a.py, tests/test_a.py`. Write a directory as `src/`, use no
   wildcards, and write `Files: none` (or `수정 파일: 없음`) for read-only work.
2. **Set the order**: link tickets whose files overlap with `tsk edit T<later> --after T<earlier>`.
   Leave the later ticket `open`. A `ready` ticket starts on its own, unchecked, when the earlier one
   becomes `done`.
3. **Dispatch**: always use `orch dispatch T<n>`. `tsk dispatch` and `tsk status T<n> started` skip the
   check. If it refuses, do not work around it: tell the user why.
   Set the earlier ticket `done` **after it is merged**, then dispatch the later one.
4. **Watch**: `orch watch T<n> ...`
   Workers run in auto mode and the project's folder is trusted at launch, so a dialog is rare. For a
   pane stopped at a permission or trust dialog, read the whole command and approve only after asking
   the user. Never answer another session's dialog with `herdr pane send-keys` on your own.
5. **Review**: run `orch review T<n>` on a ticket in `review`. A `SCOPE` line means a change outside the
   declared files or an overlap with another ticket: tell the user (check again with `orch check T<n>`).
   If the reply is `REVIEW CHANGES`, send it to the worker with `tsk reply T<n> "<instruction>" --send`
   and review again. After two rounds, stop and ask the user whether to move to a higher tier.
6. **Verify and hand over**: check the diff and the check results yourself, then `tsk edit T<n> --on you`.
   Report briefly what you checked, what you did not, and the commands the user should run.
7. **Discovered work**: for unassigned `open` tickets, only list them with your recommendation. Do not
   dispatch before the user decides.
8. **Lessons**: when the flow got stuck or the user corrected something, record it with
   `orch lesson "<situation>" "<problem>" "<proposed rule>"`. Write no company names, people's names,
   internal paths, code or secrets.

## Reserved for the user

Merge, push, `done`, deletion and permission changes are the user's decision.

This session runs in auto mode: most commands run without a dialog. `git push`, `git merge`,
`gh pr merge` and `tsk status … done` still open a dialog. Run them only after the user said yes to
that action in this session, and never reach the same effect another way (`git -C`, `sh -c`, a script,
an alias): the rules catch only the plain forms.

## Choosing the assignee

| Assignee | Kind of work | Examples |
|---|---|---|
| `small` | Clear scope and answer, one or two files | Add a simple function, edit text or settings, extend tests |
| `standard` (default) | Ordinary implementation and bug fixing | Add a feature, fix a bug whose cause is roughly known |
| `large` | Needs design judgment, or failure is costly | Changes across modules, unknown root cause, security or data |

- When unsure, use `standard`.
- Without a prefix the machine's default tool is used. To choose a tool, write `claude-standard`,
  `codex-large` and so on.
- Do not change an assignee the user chose.
- `orch review` picks the reviewer tier (never below the author's).
