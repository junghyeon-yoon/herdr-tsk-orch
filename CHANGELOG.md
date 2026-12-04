# 변경 기록

## 미출시

- 변경: Claude worker, master, chief를 `auto` 권한 모드로 시작한다. reviewer는 `dontAsk`(읽기 전용)를 유지한다.
  - worker deny 추가: `git merge`, `gh pr create`, `gh pr merge`, `orch dispatch`, `orch notify`, `orch send`, `herdr agent prompt`. allow 추가: `git show`.
  - master와 chief에 ask 추가: `git push`, `git merge`, `gh pr merge`, `tsk status * done*`. allow 추가: `git show`.
  - Codex worker에 `approvals_reviewer="auto_review"`를 넘긴다(검증하지 못함). Codex master와 chief는 사용자 확인을 우선해 `auto_review`를 넘기지 않고 폴더 신뢰만 넘긴다.
  - 한계: 규칙은 문자열 형태만 본다. `git -C . push`, `sh -c`, alias, 스크립트는 막지 못하고 `auto`에서는 묻지 않고 실행될 수 있다. README의 "권한 모드와 폴더 신뢰" 참고.
- 추가: `orch init`한 프로젝트의 폴더 신뢰를 자동 승인한다. Claude는 `orch init`과 session 시작 때 `~/.claude.json`에 repo root의 `hasTrustDialogAccepted`를 쓴다(worktree와 하위 디렉토리는 root를 따른다). Codex는 시작 인자 `-c projects=…`로 그 session에만 넘긴다(검증하지 못함). init하지 않은 폴더는 그대로 묻는다. 임시 파일은 처음부터 `0600`이고 실패하면 지운다. symlink는 가리키는 파일을 고친다. 실행 중인 Claude Code가 같은 순간에 쓴 변경은 잃을 수 있다.
- 반영하려면 설치된 plugin(또는 `orch setup`)을 갱신하고, worker 지시는 프로젝트마다 `orch init`을 다시 실행한 뒤 master와 chief session을 다시 연다.

- 추가: `orch notify "<메시지>"`. 프로젝트 master가 사용자 확인이 필요한 사안을 chief에 `[from master <프로젝트>]` 한 줄로 알린다. chief가 없거나 받을 수 없으면 `not sent: …`만 출력하고 실패하지 않는다.
  - chief는 master의 모든 응답을 추적하지 않고 지시의 도착만 확인한다. 결정은 해당 master와 직접 대화하는 것을 우선한다.
  - 권한 추가: Claude master 설정에 `Bash(orch notify:*)` allow.
  - 반영하려면 설치된 plugin(또는 `orch setup`)을 갱신하고 chief와 master session을 다시 연다.

- 변경: `orchestrate` 스킬에서 동시 worker 2개 제한 문구를 삭제했다. 제한을 세거나 거부하는 코드는 없었다.

- 변경: Claude worker는 `review`, `blocked`를 `orch handback T<n> <review|blocked> …`으로 전달한다. `tsk status`는 worker에게 모두 거부된다.
  - 원인: Bash 권한 규칙의 `*`가 따옴표 안 문장까지 일치해, `tsk status * done*` deny가 `--check "work is done"` 같은 정상 `review`를 막았다. `start`(`started`의 별칭)는 막지 못했다.
  - `orch handback`은 상태와 flag를 검사하고, 그 밖의 상태와 flag(`--state-dir`, `--clean`, `--merge`, `--again`, `--force` 등)는 `tsk`를 부르지 않고 거부한다.
  - 반영하려면 설치된 plugin(또는 `orch setup`)을 갱신하고 프로젝트마다 `orch init`을 다시 실행한다. 한쪽만 반영되면 worker가 막힌다.

- 수정: worker와 reviewer 지시가 검사 명령(`&&` 포함)까지 `&&`로 나눠 실행하게 해서 승인 대화상자에서 멈추던 문제. 이제 검사 명령은 적힌 그대로 한 번에 실행한다. 권한 규칙은 넓히지 않았다.
  - 반영하려면 설치된 plugin(또는 `orch setup`)을 갱신한 뒤, worker 지시는 프로젝트마다 `orch init`을 다시 실행한다. reviewer 지시는 설치된 `orch review`가 읽으므로 plugin 갱신 후 바로 반영된다.

- 수정: `orch status`가 보관(archived) ticket을 ticket 수, `NEEDS USER`, 패널 대기 표시에 넣던 문제.
- 수정: 보관 ticket이 `review` 같은 이전 status 때문에 파일을 계속 점유하던 문제. 이제 커밋 전 변경이나 base에 없는 커밋이 있을 때만 점유한다.

## 0.5.0

- 이름을 `herdr-tsk-orch`로 바꾸고 herdr plugin으로 만들었다. action 6개와 단축키 3개, `orch chief`, `orch keys` 추가.
- 설정 폴더가 `~/.config/herdr-tsk-orch`가 됐다. `orch setup`이 예전 폴더와 표시 블록을 옮긴다.

## 0.4.1

- `README.md`, `CHANGELOG.md`를 제외한 문서를 영어로 바꿨다. 동작 규칙은 같다.
- `AGENTS.md`의 절 제목이 `## herdr/tsk collaboration`이 됐다. 기존 한국어 절도 인식하며, `orch init`을 다시 실행하면 언어 줄만 영어로 바뀐다.

## 0.4.0

- 프로젝트별 master와 총괄 master: `orch master`, `orch status`, `orch send`, `oversee` 스킬.
- master가 사용자에게 하는 보고는 한국어.
- 반영하려면 `./install.sh`(또는 `orch setup`)와 프로젝트마다 `orch init`을 다시 실행한다.

## 0.3.0

- 언어 규칙: tsk ticket 내용은 프로젝트 언어, 그 밖(agent 간, session 간, session 안, `tsk reply`)은 영어.
- 반영하려면 프로젝트마다 `orch init`을 다시 실행하고 `AGENTS.md`를 커밋한다.

## 0.2.0

- `orch dispatch`, `orch check` 추가. ticket 설명의 `수정 파일:` 줄이 필수가 됐다.
- 후속 ticket은 `ready`가 아니라 `open`으로 둔다 (`ready`는 검사 없이 자동 시작).
- 반영하려면 프로젝트마다 `orch init`을 다시 실행한다.
- 수정: 새 패널이 준비되기 전이면 reviewer 시작이 간헐적으로 실패했다 (`agent_pane_busy`): 재시도한다.

## 0.1.0

- 첫 버전: 설치 스크립트, `orch` 명령, `orchestrate` 스킬, Claude Code와 Codex 어댑터.
- 반영한 교훈
  - 같은 파일을 고치는 작업을 병렬로 시작하면 병합 충돌이 난다: 순서를 `--after`로 묶는다.
  - 인라인 스크립트와 여러 줄 커밋 메시지는 Claude 권한 확인에서 멈춘다: worker 지시에서 금지한다.
  - Codex 기본 sandbox는 git worktree에서 커밋할 수 없다: 실행기가 필요한 경로만 연다.
  - Codex reviewer가 `~/.tsk` 쓰기 허용을 물려받아 worktree에 쓸 수 있었다: 역할마다 보호 경로를 다시 닫는다.
