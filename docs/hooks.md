# 훅 (Claude Code)

훅은 두 가지만 한다. 문서가 바뀐 것을 대기열에 적는다. 세션에 한 줄을 알려 준다. 위키를 고치는 일은 훅이 하지 않는다. 에이전트가 `kwiki sync` 뒤에 한다.

## 설치와 제거

```bash
cd <프로젝트 폴더>
kwiki hooks show    --wiki ./wiki     # 무엇이 들어갈지 미리 보기(파일을 고치지 않음)
kwiki hooks install --wiki ./wiki     # ./.claude/settings.json 에 병합
kwiki hooks uninstall --wiki ./wiki   # kwiki 가 넣은 항목만 빼기
```

- 기본은 프로젝트 설정(`./.claude/settings.json`). `--scope user` 는 사용자 설정(`~/.claude/settings.json`), `--settings <파일>` 은 그 파일.
- 기존 훅과 다른 키는 그대로 둔다. 고치기 전에 같은 폴더에 `settings.json.kwiki-bak-<시각>` 백업을 남긴다.
- 두 번 설치해도 항목이 겹치지 않는다. 같은 위키의 kwiki 항목을 빼고 다시 넣는다.
- `--events post-tool-use,session-start` 처럼 쉼표로 고르면 그 훅만 넣는다(이름: `post-tool-use`, `session-start`, `user-prompt-submit`, `stop`, `session-end`). 다섯 개를 넣었다가 고른 것만으로 다시 설치하면 나머지는 빠진다. 사용자 설정에 넣을 때는 앞의 두 개만으로도 「쓴 문서를 대기열에」와 「세션 시작 때 한 줄」이 된다.
- `kwiki hooks show --diff` 는 설정 파일을 고치지 않고 바뀔 줄만 unified diff 로 보인다. 남의 설정이나 사용자 전역 설정을 바꾸기 전에 이 출력을 보이고 승인을 받는다.
- 문서 폴더에 `--include` 글롭이 걸려 있으면 훅도 그 글롭에 맞는 파일만 대기열에 넣는다.
- 설정 파일이 JSON 으로 읽히지 않으면 아무것도 바꾸지 않고 까닭을 말한 뒤 종료코드 1 로 끝난다.
- 훅 명령에는 `bin/kwiki` 와 위키의 절대 경로가 들어간다. 스킬 폴더나 위키를 옮겼으면 제거하고 다시 설치한다.
- 위키가 여럿이면 위키마다 설치한다. 항목은 위키 경로로 구별된다.
- Claude Code 는 세션을 시작할 때 훅 설정을 읽는다. 설치한 뒤 새 세션부터 적용된다.

## 훅 다섯 개

| 사건 | 언제 | 하는 일 | 모델이 보는 것 |
|---|---|---|---|
| `PostToolUse` (`Write\|Edit\|MultiEdit\|NotebookEdit`) | 에이전트가 파일 도구로 파일을 쓴 직후 | 그 파일이 문서 폴더 안이면 대기열에 한 줄(`new` 또는 `changed`). 본문을 읽거나 해시하지 않는다 | 없음 |
| `SessionStart` | 세션 시작 | 문서 폴더를 빠르게 훑어(크기·수정 시각만) 달라진 파일을 대기열에. 그 뒤 한 줄 주입 | 한 줄 |
| `UserPromptSubmit` | 사용자가 말을 보낼 때마다 | 한 줄 주입. 빠른 훑기는 60초에 한 번만 | 한 줄 |
| `Stop` | 에이전트가 답을 끝낼 때 | 대기열이 남아 있으면 `.kwiki/pending` 표시. 멈춤을 막지 않는다 | 없음 |
| `SessionEnd` | 세션 종료 | `Stop` 과 같음 | 없음 |

주입되는 한 줄:

```
kwiki: 지식 위키가 있습니다(<위키 경로>). 자료에 관한 질문은 위키의 SKILL.md·_index.md부터 읽고 출처를 인용해 답하세요. 대기열 3건(`kwiki sync`).
```

대기열이 비어 있으면 뒤 문장이 빠진다. `config.json` 의 `auto_sync` 가 `true` 이고 대기열이 있으면 「이 세션에서 먼저 `kwiki sync` 를 처리하세요」가 붙는다. `lang` 이 `en` 이면 영어로 나온다.

## settings.json 에 들어가는 모양

`kwiki hooks show` 의 출력과 같다. 경로는 설치한 곳에 따라 달라진다.

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Write|Edit|MultiEdit|NotebookEdit",
        "hooks": [
          { "type": "command", "command": "python3 ~/.claude/skills/kwiki/bin/kwiki hook post-tool-use --wiki ~/notes/wiki", "timeout": 5 }
        ]
      }
    ],
    "SessionStart": [
      { "hooks": [ { "type": "command", "command": "python3 ~/.claude/skills/kwiki/bin/kwiki hook session-start --wiki ~/notes/wiki", "timeout": 5 } ] }
    ],
    "UserPromptSubmit": [
      { "hooks": [ { "type": "command", "command": "python3 ~/.claude/skills/kwiki/bin/kwiki hook user-prompt-submit --wiki ~/notes/wiki", "timeout": 5 } ] }
    ],
    "Stop": [
      { "hooks": [ { "type": "command", "command": "python3 ~/.claude/skills/kwiki/bin/kwiki hook stop --wiki ~/notes/wiki", "timeout": 5 } ] }
    ],
    "SessionEnd": [
      { "hooks": [ { "type": "command", "command": "python3 ~/.claude/skills/kwiki/bin/kwiki hook session-end --wiki ~/notes/wiki", "timeout": 5 } ] }
    ]
  }
}
```

실제 설치본에는 `~` 대신 절대 경로가 들어간다.

## 왜 훅 안에서 모델 작업을 하지 않나

- 훅은 사용자의 흐름 중간에 돈다. `PostToolUse` 와 `UserPromptSubmit` 는 끝날 때까지 세션이 기다린다. 문서를 읽고 위키를 고치는 일은 몇 분이 걸린다.
- 훅은 시간 제한(여기서는 5초)이 지나면 끊긴다. 쓰다 끊긴 위키는 쓰지 않은 위키보다 나쁘다.
- 위키를 고치는 일에는 잠금과 read-back, 단계별 검사가 필요하다. 사람이 보고 있는 세션에서 에이전트가 하는 것이 맞다.

그래서 훅은 「무엇이 바뀌었다」만 적고 끝난다. 적는 일도 시간 한도(1.5초) 안에서만 한다. 문서가 많아 다 못 훑으면 어디까지 봤는지 기억해 두었다가 다음 번에 이어서 본다. 훅 명령은 어떤 입력에도 종료코드 0 으로 끝나고, 오류는 `.kwiki/log.jsonl` 에만 남는다.

## 무엇이 잡히고 무엇이 늦게 잡히나

- 에이전트가 `Write`·`Edit` 도구로 문서 폴더에 쓴 파일: 바로 잡힌다.
- 그 밖의 변화(탐색기에서 넣은 파일, 셸 명령으로 만든 파일, 지운 파일, 다른 프로그램이 고친 파일): 다음 `SessionStart` 나 `UserPromptSubmit` 의 빠른 훑기에서 잡힌다.
- 빠른 훑기는 크기와 수정 시각만 본다. 둘 다 그대로인 채 내용만 바뀐 파일은 놓친다. `kwiki sync`(또는 `kwiki scan`)는 내용 해시로 견주므로 놓치지 않는다.
- 훅이 대기열에 넣은 것은 「후보」다. `kwiki sync` 가 해시로 확인해서, 내용이 그대로면 배치로 만들지 않는다.

## 대화 기록 기능 (기본 꺼짐)

`.kwiki/config.json` 의 `"transcripts": true` 로 켠다. 켜면 `Stop`·`SessionEnd` 훅이 그 세션의 기록 파일 경로를 대기열에 넣는다(세션마다 한 번). 훅은 기록을 읽지 않는다. 다음 `kwiki sync` 에서 `kind: transcript` 배치가 되고, 에이전트가 `prompts/transcript.md` 대로 오래갈 사실만 뽑는다.

주의:

- 대화 기록에는 사용자가 붙여 넣은 글, 파일 내용, 도구 출력이 그대로 들어 있다. 개인 정보와 비밀 값이 섞여 있을 수 있다.
- 켜면 기록의 정규화본(전체 글)이 `.kwiki/normalized/` 에 복사된다. 위키 폴더를 남과 나눈다면 켜지 않는다.
- 뽑은 사실의 출처는 `transcript/<세션 식별값>` 으로 남는다. 기록 파일이 나중에 지워지면 원문을 다시 확인할 수 없다.

## 다른 에이전트

훅이 없는 에이전트(Codex 등)는 `kwiki agents-md --write AGENTS.md` 로 안내 조각을 넣는다. 조각은 「질문은 위키부터」, 「문서를 바꿨으면 `kwiki sync`」, 「시작할 때 `kwiki status`」를 말한다. 바뀐 문서는 `kwiki sync` 가 해시로 찾으므로 훅이 없어도 빠지지 않는다. 다만 누군가 `kwiki sync` 를 돌려야 한다.
