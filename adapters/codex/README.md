# Codex adapter

Codex permissions are not stored in a file. `orch agent` computes them per worktree at launch and passes
them as `-c` arguments.

## Verified (codex-cli 0.174.0, macOS, `codex sandbox`)

- With the default `:workspace` permissions, `git add`/`commit` fail in a git worktree.
- Opening that worktree's git directory plus the shared `objects`, `refs` and `logs` makes commits work.
  Opening only the parent `.git/worktrees` still fails.
- `.git/hooks` and `.git/config` stay unwritable.
- `tsk add` and `tsk list` work inside the sandbox, and `~/.tsk/config.toml` can be kept read-only.
- A commit may print a `packed-refs.lock` warning, but it succeeds.

## Auto approval and folder trust (not verified: no `codex` on the machine that made this change)

- Only the worker gets `-c approvals_reviewer="auto_review"`, so its requests to leave the sandbox go
  to Codex's reviewer instead of a dialog. The reviewer role keeps `-a never` and read-only.
- Master and chief get no approval override: the user's confirmation for push, merge and `done` comes
  first, so they run with the user's own Codex approval settings.
- For an initialised project, every role gets `-c projects={"<repo root>"={trust_level="trusted"}, ...}`
  (a worker also lists its worktree, since inheritance by worktrees is not documented). Nothing is
  written to `~/.codex/config.toml`; the override replaces the user's `projects` table for that
  session only. Folders that are not initialised keep the dialog.
- To check: that `-c projects={…}` with absolute paths parses, that it skips the trust dialog in a
  worktree, and how `auto_review` treats `git push` or `tsk status … done`.

## Not verified

- A logged-in Codex agent: real dispatch, reporting, approval dialogs, herdr state detection
- Behaviour of the directory trust dialog and of the trust override above
- The model IDs in `config/env.example.json`

## Cautions

- If `~/.codex/config.toml` sets `sandbox_mode`, the permission profile above is ignored. `orch doctor`
  warns about it.
- There is no command blocking equivalent to Claude's `deny` list. Commands such as
  `tsk status ... done`, `git push` and `git merge` are held back by instructions only, and a worker's
  `auto_review` may approve them.
- A worker can write `refs`, so it can move other branches.
