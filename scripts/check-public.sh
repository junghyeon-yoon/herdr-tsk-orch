#!/bin/sh
# Fail if tracked files contain likely secrets or details of this machine.
set -eu
cd "$(dirname "$0")/.."
bad=0
scan() {
  if git grep -nIiE "$1" -- . ':!scripts/check-public.sh'; then
    echo "^ possible $2" >&2
    bad=1
  fi
}
scan '(ghp|gho|ghs|github_pat)_[A-Za-z0-9_]{20,}' "GitHub token"
scan 'sk-[A-Za-z0-9_-]{20,}' "API key"
scan 'AKIA[0-9A-Z]{16}' "AWS key"
scan 'BEGIN [A-Z ]*PRIVATE KEY' "private key"
scan '/(Users|home)/[a-z0-9_.-]+/' "personal path"
scan '[A-Za-z0-9._%+-]+@(gmail|naver|daum|kakao|outlook)\.[a-z]+' "personal e-mail"
# Machine details are read at run time so they are never written down here.
user=$(id -un)
# The repository's own "owner/name" is public by definition and is not a finding.
own=$(git remote get-url origin 2>/dev/null | sed -E 's#^.*github\.com[:/]##; s#\.git$##') || own=
if git grep -nIiE "(^|[^A-Za-z0-9])$user([^A-Za-z0-9]|\$)" -- . ':!scripts/check-public.sh' |
  { if [ -n "$own" ]; then sed "s#$own##g" | grep -iE "(^|[^A-Za-z0-9])$user([^A-Za-z0-9]|\$)"; else cat; fi; }; then
  echo "^ possible local user name" >&2
  bad=1
fi
[ "$bad" = 0 ] && echo "clean"
exit "$bad"
