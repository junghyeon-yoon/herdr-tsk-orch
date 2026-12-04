#!/bin/sh
# Install herdr, tsk and the agent CLIs, then apply the playbook settings.
# usage: ./install.sh [--tools claude,codex] [--default-tool claude|codex] [--dry-run]
set -eu
cd "$(dirname "$0")"
tools=claude,codex
default_tool=claude
dry=0
while [ $# -gt 0 ]; do
  case "$1" in
    --tools) tools=$2; shift 2 ;;
    --default-tool) default_tool=$2; shift 2 ;;
    --dry-run) dry=1; shift ;;
    *) sed -n '2,3p' "$0"; exit 2 ;;
  esac
done

run() {
  echo "+ $*"
  [ "$dry" = 1 ] || "$@"
}
# Steps that may report "already done" must not stop the install.
try() { run "$@" || echo "  (skipped: see the message above)"; }
need() { command -v "$1" >/dev/null 2>&1; }

if ! need brew; then
  echo "Homebrew is required: https://brew.sh" >&2
  exit 1
fi
need python3 || run brew install python
need git || run brew install git
need herdr || run brew install herdr
need tsk || run brew install smarzban/tap/tsk
need gh || run brew install gh
case ",$tools," in *,claude,*) need claude || run brew install --cask claude-code ;; esac
case ",$tools," in *,codex,*) need codex || run brew install --cask codex ;; esac

run python3 bin/orch setup --default-tool "$default_tool"
for tool in $(echo "$tools" | tr ',' ' '); do
  try herdr integration install "$tool"
  try tsk setup "$tool"
done
try tsk setup herdr
try herdr server reload-config

cat <<'NEXT'

Done. Do these yourself (they use your own accounts):
  claude            # log in to Claude Code
  codex login       # log in to Codex
  gh auth login     # GitHub CLI
Then per project:
  orch init <repo> --test "<test command>"
If Homebrew refuses the tsk tap: brew trust --formula smarzban/tap/tsk
NEXT
