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

## Not verified

- A logged-in Codex agent: real dispatch, reporting, approval dialogs, herdr state detection
- Behaviour of the directory trust dialog
- The model IDs in `config/env.example.json`

## Cautions

- If `~/.codex/config.toml` sets `sandbox_mode`, the permission profile above is ignored. `orch doctor`
  warns about it.
- There is no command blocking equivalent to Claude's `deny` list. Commands such as
  `tsk status ... done` are held back by instructions only.
- A worker can write `refs`, so it can move other branches.
