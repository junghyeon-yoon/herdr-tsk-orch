# herdr-tsk-orch

[herdr](https://herdr.dev)와 [tsk](https://gettsk.sh)로 master 에이전트가 worker 에이전트에게
일을 나눠 맡기는 반자동 흐름. Claude Code와 OpenAI Codex CLI를 대상으로 한다.

## herdr plugin으로 설치

```sh
herdr plugin install junghyeon-yoon/herdr-tsk-orch
herdr plugin action invoke setup --plugin herdr-tsk-orch   # 도구 설치, 설정, 단축키
```

`setup`은 팝업에서 실행할 명령을 먼저 보여주고 확인을 받는다. herdr와 `python3`는 미리 있어야 한다.

| 단축키 | 동작 | action |
|---|---|---|
| `prefix+u` | 프로젝트별 현황 | `status` |
| `prefix+m` | 지금 패널의 프로젝트 master 열기 (필요하면 초기화) | `master` |
| `prefix+shift+m` | 총괄 master 열기 | `chief` |
| (없음) | 프로젝트 초기화, 설치, 점검 | `init`, `setup`, `doctor` |

단축키가 없는 동작은 `herdr plugin action invoke <action> --plugin herdr-tsk-orch`로 실행한다.
이미 쓰는 키와 겹치면 그 단축키는 등록하지 않는다.

업데이트: `herdr plugin update herdr-tsk-orch` 후 `setup`을 다시 실행한다(`orch`와 스킬 링크가 plugin 폴더를 가리킨다).
삭제: `herdr plugin uninstall herdr-tsk-orch`. `config.toml`의 `herdr-tsk-orch` 표시 블록, 링크,
`~/.config/herdr-tsk-orch`는 남으므로 직접 지운다.

## plugin 없이 설치 (컴퓨터마다 한 번)

Homebrew가 필요하다.

```sh
git clone https://github.com/junghyeon-yoon/herdr-tsk-orch && cd herdr-tsk-orch
./install.sh --dry-run                        # 실행할 명령만 보기
./install.sh --tools claude,codex --default-tool claude
claude            # 로그인
codex login       # 로그인
gh auth login
orch doctor
```

`~/.local/bin`이 PATH에 있어야 `orch`를 이름으로 실행할 수 있다.
plugin 단축키까지 직접 설치하려면 `orch keys`를 쓴다(plugin이 등록돼 있어야 동작한다).
저장소 폴더를 옮기면 `./install.sh`를 다시 실행한다(스킬과 `orch`는 링크다).

설치 스크립트가 하는 일:

| 대상 | 내용 |
|---|---|
| 도구 | 없는 것만 설치: herdr, tsk, gh, claude-code, codex |
| `~/.config/herdr-tsk-orch/env.json` | 기본 도구와 등급별 모델 (처음 한 번 생성) |
| `~/.tsk/config.toml` | 표시된 블록에 `small`/`standard`/`large`, `claude-*`, `codex-*` 프로필 (변경 전 백업) |
| `~/.claude/skills`, `~/.agents/skills` | `orchestrate` 스킬 링크 |
| herdr, tsk | 에이전트 연동, tsk 스킬, 단축키 |

## 프로젝트마다 한 번

```sh
orch init ~/code/my-project --test "make test" --lang ko
```

`--lang`은 tsk ticket 내용의 언어다. agent 간, session 간, session 안에서는 별도 요청이 없으면 영어를 쓴다.
`AGENTS.md`, `CLAUDE.md`를 만들거나 덧붙인다. 확인하고 커밋한 뒤 dispatch한다.
검사 명령은 worker가 스스로 바꿀 수 없도록 `~/.config/herdr-tsk-orch/projects.json`에 저장한다.

## 사용

herdr에서 프로젝트 폴더로 이동해 에이전트를 실행하고 요청한다.

- Claude Code: `/orchestrate <요청>` (총괄은 `/oversee`)
- Codex: `$orchestrate <요청>`
- 스킬을 지원하지 않는 도구: "`skills/orchestrate/SKILL.md`를 읽고 따라라"

| 명령 | 용도 |
|---|---|
| `orch dispatch T1` | 같은 파일을 가진 미병합 ticket이 없을 때만 실행 |
| `orch check T1` | 선언 밖 수정과 겹침 확인 |
| `orch watch T1 T2` | 보고 또는 승인 대기까지 감시 |
| `orch review T1` | 읽기 전용 reviewer 실행 |
| `orch handback T1 review\|blocked …` | worker의 `review`, `blocked` 전달 (아래 [worker의 전달](#worker의-전달)) |
| `orch lesson "상황" "문제" "제안"` | 교훈 기록 (이 컴퓨터에만) |
| `orch doctor` | 설치 상태 확인 |

모델은 `env.json`에서 바꾼다. `review_tool`을 `"codex"`처럼 지정하면 다른 도구로 교차 리뷰한다.
Codex 모델 ID는 확인되지 않은 예시이므로 계정에서 쓸 수 있는 값으로 맞춘다.

## 프로젝트별 master와 총괄 master

herdr workspace마다 프로젝트 master를 하나씩 두고, 필요하면 그 위에 총괄 master(chief)를 둔다.

```
사용자 ── chief (/oversee) ──┬── master-project-a ── worker, reviewer
                            └── master-project-b ── worker, reviewer
```

| 명령 | 용도 |
|---|---|
| `orch master <프로젝트>` | 그 workspace에 `master-<이름>` session을 연다 (이미 있으면 알려준다) |
| `orch status [프로젝트]` | master 상태, ticket 수, 사용자가 볼 것 |
| `orch send <프로젝트> "<지시>"` | 프로젝트 master에게 지시 전달 |
| `orch notify "<메시지>"` | 프로젝트 master가 chief에 확인 필요 알림 전달 |

chief는 업무를 프로젝트에 나눠 주고, 챙길 알림이 있는지 알려 준다. master의 모든 응답을 추적하지 않으며
지시를 보낸 뒤에는 도착만 확인한다. 결정은 해당 master와 직접 대화해서 하는 것을 우선한다(chief를 거쳐
전달할 수도 있다). 사용자에게 하는 보고는 한국어, master 사이의 지시와 알림은 영어다. 대상은 `orch init`을
한 프로젝트다.

master는 결정, 승인 대화상자, review 인계, 막힘처럼 사용자가 필요할 때 `orch notify`를 실행한다.

- chief에는 `[from master <프로젝트>] <메시지>` 한 줄이 간다. 줄바꿈은 공백이 되고, 폴더 이름이 겹치는
  프로젝트는 전체 경로를 쓴다.
- chief가 없거나 대화상자에 있으면(herdr가 `agent_blocked`로 입력 전에 거부) `not sent: …`만 출력하고
  종료 코드는 0이다. 다시 보내거나 쌓아 두지 않으므로, 놓친 것은 `orch status`로 확인한다.
- Claude master는 `Bash(orch notify:*)`가 미리 허용돼 묻지 않고 보낸다. worker는 `orch notify`가 거부된다.
- 알림은 승인이나 지시가 아니다. `[from chief]`, `[from master …]` 표시는 약속일 뿐 인증이 아니다.

## 같은 파일 동시 수정 방지

ticket마다 worktree가 따로라 서로 덮어쓰지는 않지만, 병합할 때 충돌할 수 있다.
그래서 ticket은 자기 작업이 base 브랜치에 들어갈 때까지 파일을 "점유"한다.

- 설명에 `수정 파일:` 줄을 적는다. 없으면 `orch dispatch`가 거부한다.
- 점유 범위는 선언한 경로와 실제로 바뀐 파일(커밋 전 변경 포함)이다.
- 병합(squash 포함)하거나 브랜치를 지우면 `done` ticket의 점유가 풀린다.
- 보관(archived)한 ticket은 status와 무관하게, 커밋 전 변경이나 base에 없는 커밋이 있을 때만 점유한다.
  브랜치와 worktree가 없으면 아무것도 점유하지 않는다. `orch status`는 보관 ticket을 세지 않는다.
- `orch review`와 `orch check`는 선언 밖 수정을 `SCOPE`로 알린다.

한계:

- `tsk dispatch`, 보드에서의 시작, `--after` 자동 시작은 검사를 거치지 않는다.
- 파일 수정 자체를 막는 잠금이 아니다. worker 지시와 사후 검사에 의존한다.
- squash 병합한 뒤 base에서 같은 파일이 또 바뀌면 미병합으로 판단한다. 브랜치를 지우면 풀린다.
- 파일이 달라도 의미상 충돌(함수 이름 변경 등)은 잡지 못한다.

## worker의 전달

Claude worker는 `tsk status`를 직접 쓸 수 없고 `orch handback`으로 `review`, `blocked`만 전달한다.

```sh
orch handback T12 review --on coordinator --done "…" --check "…" --check "…" --next "…"
orch handback T12 blocked --on coordinator --why "…" --needs "…" --option "…"
```

- 원인: Claude Code의 Bash 권한 규칙에서 `*`는 공백과 따옴표 안 문장까지 일치하고, deny가 allow보다 먼저다.
  그래서 `tsk status * done*` 같은 deny가 `--check "work is done"`처럼 문장에 단어가 든 정상 `review`도 막았다.
  끝을 고정한 glob(`* done`)도 같은 문장을 막는다. 또 `start`(`started`의 별칭)는 막지 못했다.
- `orch handback`은 상태(`review`, `blocked`)와 flag(`review`: `--done --next --on --check`,
  `blocked`: `--why --needs --on --option`)를 검사한 뒤 shell 없이 `tsk status`를 부른다.
  값은 `--flag=value`로 넘겨 `-`로 시작하는 값도 그대로 전달한다. 그 밖의 상태와 flag
  (`--state-dir`, `--clean`, `--merge`, `--again`, `--force` 등)는 거부하고 `tsk`를 부르지 않는다.
- worker 권한: allow `Bash(orch handback:*)`, deny `Bash(tsk status:*)`. 문장에 어떤 단어가 있어도 되고,
  직접 `tsk status`는 `open`, `ready`, `start`를 포함해 모두 거부된다.
- 한계: 절대 경로나 `env`로 부른 `tsk status`는 deny에 걸리지만 `sh -c '…'`처럼 감싼 호출은 벗어난다.
  worker는 `auto`로 실행되므로 이런 호출은 묻지 않고 실행될 수 있다([권한 모드와 폴더 신뢰](#권한-모드와-폴더-신뢰)).
- 적용: worker 지시문은 프로젝트마다 `orch init`을 다시 실행해야 반영되고, 권한은 설치된 `orch`(plugin)를
  갱신해야 반영된다. 한쪽만 반영되면 worker가 전달하지 못하고 막히므로 둘을 함께 적용한다.

## 권한 모드와 폴더 신뢰

| session | Claude Code | Codex |
|---|---|---|
| worker | `auto`. deny: `git push`, `git merge`, `gh pr create`, `gh pr merge`, `tsk status`, `tsk dispatch`, `tsk clean`, `tsk trash`, `orch dispatch`, `orch notify`, `orch send`, `herdr agent prompt` | `:workspace` sandbox, `-a on-request`, `approvals_reviewer="auto_review"` |
| reviewer | `dontAsk` (읽기 전용 유지) | `:read-only`, `-a never` |
| master, chief | `auto`. ask: `git push`, `git merge`, `gh pr merge`, `tsk status * done*` | 승인 설정을 바꾸지 않는다(`auto_review` 없음). 폴더 신뢰만 넘긴다 |

- `auto`에서는 어느 규칙에도 없는 명령을 대화상자 대신 Claude Code의 classifier가 판단한다.
  deny와 ask, 좁은 allow는 그대로 적용된다.
- allow에는 읽기 명령, worker의 커밋과 `orch handback`, 프로젝트 검사 명령(적힌 그대로 하나)이 있다.
- 폴더 신뢰: `orch init`과 Claude session 시작(`orch agent`, `orch master`, `orch chief`) 때
  `~/.claude.json`의 `projects.<repo root>.hasTrustDialogAccepted`를 `true`로 둔다. worktree와 하위
  디렉토리는 main checkout의 root 신뢰를 쓰므로 root 하나만 쓴다. 다른 값은 바꾸지 않는다.
- 대상은 `orch init`한 프로젝트뿐이다. chief는 그 폴더가 init한 프로젝트일 때만 신뢰한다. 그 밖의 폴더는
  대화상자가 그대로 뜬다. `~/.claude.json`이 없으면(Claude Code를 처음 쓰는 기기) 만들지 않는다.
- Codex는 파일을 쓰지 않고 시작할 때 `-c projects={"<root>"={trust_level="trusted"}, …}`로 그 session에만
  신뢰를 넘긴다(worker는 worktree 경로도 함께). 이 session의 사용자 `projects` 표를 대신한다.

한계 (사용자가 받아들인 것):

- merge, push, `done`을 사용자 확인 후로 **보장하지 못한다.** 규칙은 문자열 형태만 본다.
  `git push`, `env git push`, 절대 경로는 걸리지만 `git -C . push`, `sh -c 'git push'`, alias, 스크립트,
  검사 명령 같은 허용된 인터프리터를 통한 실행은 벗어나고, `auto`에서는 묻지 않고 실행될 수 있다.
- worker는 deny, master와 chief는 ask다. master는 사용자 확인 뒤 직접 merge와 `done`을 해야 하기 때문이다.
- ask는 사람이 답했다고 보장하지 않는다. 다른 session이 `herdr pane send-keys`로 대화상자에 답할 수 있다.
  스킬은 이를 금지하지만 설정으로 막지는 않는다.
- `tsk status * done*` ask는 문장에 `done`이 든 다른 상태 변경에서도 묻는다(묻기만 하므로 받아들인다).
- Codex에는 명령 단위 차단 목록(deny, ask)이 없어 지시문에만 의존한다. Codex master와 chief는 사용자 확인을
  우선해 `auto_review`를 쓰지 않고 Codex 자신의 승인 설정(사용자 설정)으로 실행된다. 그 설정이 묻지 않는
  모드라면 push, merge, `done`도 묻지 않는다. Codex worker는 `auto_review`가 sandbox 밖 요청(네트워크가
  필요한 push 포함)을 허용할 수 있다.
- worker의 `orch send`, `herdr agent prompt` deny는 다른 session에 지시를 보내는 일반적인 형태만 막는다.
  `herdr pane send-keys`나 감싼 호출은 막지 못한다.
- `~/.claude.json`은 실행 중인 Claude Code도 쓴다. orch는 값이 없을 때만 읽고 고쳐 바꿔 넣으므로, 그 사이에
  실행 중인 Claude Code가 쓴 변경은 **잃을 수 있다.**
- `~/.claude.json`에는 계정 정보가 있다. orch는 임시 파일을 처음부터 `0600`으로 만들고(`O_EXCL`), 원본의
  권한을 복사한 뒤 바꿔 넣는다. 실패하면 임시 파일을 지우고 원본은 그대로 둔다. symlink면 가리키는 파일을
  고치고 link는 그대로 둔다.

## 교훈 반영

1. 작업 중에 `orch lesson`으로 `~/.config/herdr-tsk-orch/lessons.md`에 남긴다.
2. 일반화할 수 있는 것만 골라 층을 정해 고친다.
   - 공통 규칙: `skills/orchestrate/SKILL.md`
   - worker 지시: `templates/worker-prompt.txt` (`orch init`을 다시 실행해야 반영)
   - 도구별 권한: `adapters/`, `bin/orch`
3. `python3 -m unittest discover -s tests` → `scripts/check-public.sh` → `CHANGELOG.md` → 커밋.

## 안전

- **권한 목록은 격리 장치가 아니다.** Claude worker는 파일을 고치고 검사 명령으로 실행할 수 있어
  임의 코드 실행이 가능하다. 신뢰하는 저장소에서만 쓴다.
- Codex에는 명령 단위 차단 목록이 없다. 자세한 것은 `adapters/codex/README.md`.
- 병합, push, `done`, 삭제는 사용자가 한다. 설정은 일반적인 형태만 막는다(위 한계).
- 이 저장소는 공개용이다. 회사 코드, 이름, 내부 경로, 토큰을 넣지 않는다. 회사 전용 내용은 내부 fork에 둔다.
- 회사에서 쓰기 전에 에이전트 자동 실행과 외부 저장소 사용이 정책에 맞는지 확인한다.

## 검증 상태

[docs/verification.md](docs/verification.md)
