# kwiki

kwiki는 에이전트가 문서 폴더에서 출처가 붙은 위키를 짓고 고치게 하는 스킬이다.
이 README는 2026-12-02 판을 설명한다.

## Executive summary

**지배 메시지.** kwiki를 쓰면 에이전트가 문서 폴더에서 출처 줄이 붙은 위키를 짓고, 문서가 바뀌면 바뀐 문서만 위키에 반영한다.

**핵심 메시지.**

1. **에이전트가 위키를 쓰고 스크립트는 기계적인 일만 한다.** 스크립트는 파이썬 3.9 표준 라이브러리만 쓴다. 그래서 사용자는 패키지와 모델 API 키를 따로 준비하지 않는다. [→ 역할](#roles)
2. **에이전트는 5단계로 위키를 짓고 고친다.** Claude Code는 시험 자료의 위키를 105초에 지었다. 단계마다 지침이 따로 있어서 에이전트는 그 단계의 지침만 읽는다. [→ 단계](#stages)
3. **kwiki는 바뀐 문서만 위키에 반영한다.** Claude Code는 문서 1개를 더한 점진 갱신을 69초에 끝냈다. kwiki는 바뀐 값을 지우지 않고 `SUPERSEDED` 로 남긴다. [→ 점진 갱신](#incremental)
4. **훅은 대기열에 적기만 한다.** 훅은 빠른 훑기를 60초에 한 번만 한다. 그래서 사용자의 세션은 훅을 오래 기다리지 않는다. [→ 훅](#hooks)
5. **Claude Code 는 작은 자료 시험을 끝까지 실행했다.** 에이전트는 채점 항목 8개를 매번 맞혔다. 다만 작성자는 점진 갱신의 정확도를 확인하지 않았다. [→ 시험](#test) · [→ 한계](#limits)

**다음 단계.**

1. 레포를 `~/.claude/skills/kwiki` 에 받는다.
2. `bin/` 폴더를 PATH 에 넣는다.
3. `kwiki --help` 로 설치를 확인한다.

명령은 [설치 절](#install)에 있다.

<a id="terms"></a>
## 이 README는 아래 용어를 한 뜻으로만 쓴다

| 용어 | 뜻 |
|---|---|
| 에이전트 | 사용자가 쓰는 코딩 에이전트(Claude Code, Codex 등). 위키를 읽고 쓴다 |
| 서브에이전트 | 에이전트가 일을 나눠 맡기는 하위 에이전트 |
| 스크립트 | `kwiki` 명령. 모델을 부르지 않는다 |
| 문서 | 사용자가 문서 폴더에 둔 원본 파일 |
| 원문 | 문서에 적힌 글 그대로 |
| 자료 | 한 번에 다루는 문서의 묶음 |
| 위키 | 에이전트가 문서에서 뽑은 사실을 모은 마크다운 폴더 |
| 짓기 | 에이전트가 위키를 처음 만드는 일 |
| 쪽 | 위키 안의 마크다운 파일 하나 |
| 사실 줄 | 쪽 안에서 사실 하나를 적은 글머리표 한 줄 |
| 출처 줄 | 사실 줄 끝의 `[source_id \| as-of]`. 문서와 기준 날짜를 가리킨다 |
| 대상 | 문서가 말하는 사람, 조직, 개념, 사건 같은 것. 대상 하나에 쪽 하나를 둔다 |
| 대기열 | 바뀐 문서의 목록. 훅과 `kwiki scan` 이 적는다 |
| 배치 | 스크립트가 한 번에 읽도록 묶은 문서 묶음 |
| 초안 | extract 단계가 `.kwiki/staging/` 에 쓴 임시 쪽 |
| 잠금 | 위키의 쪽을 한 에이전트만 쓰게 하는 표시 |
| 지침 | `prompts/` 의 마크다운 파일. 에이전트가 단계마다 읽는다 |
| 프로필 | 분야별 규칙을 적은 마크다운 파일 하나 |
| 훅 | Claude Code 가 정해진 때에 실행하는 명령(hook) |
| 점진 갱신 | 새 문서, 바뀐 문서, 지운 문서만 처리해 위키를 고치는 일 |
| 빠른 훑기 | 훅이 문서의 크기와 수정 시각만 보고 바뀐 문서를 찾는 일 |
| 작성자 | 이 레포를 만든 쪽 |

<a id="roles"></a>
## 에이전트가 위키를 쓰고 스크립트는 기계적인 일만 한다

kwiki는 모델 API 를 따로 부르는 프로그램이 아니다. 사용자가 지금 쓰는 에이전트가 자기 도구로 위키를 짓고 고친다.

- **에이전트.** 에이전트는 문서를 읽고, 사실을 고르고, 쪽을 쓰고, 원문과 대조한다.
- **스크립트.** 스크립트는 문서 정규화, 바뀐 문서 찾기, 배치, 대기열, 잠금, 검사, 색인을 맡는다.
- **위키.** 위키는 평범한 마크다운 폴더다. 어떤 에이전트든 위키를 읽기 전용으로 열 수 있다.

그래서 사용자는 에이전트를 바꿔도 같은 위키를 계속 쓴다.

kwiki는 방법을 Anthropic 의 [knowledge-wiki 퀵스타트](https://github.com/anthropics/claude-quickstarts/tree/main/managed-agents/knowledge-wiki)(MIT)에서 가져왔다.
원본은 Managed Agents API 로 에이전트 여럿을 띄우는 노트북이다. 원본은 M&A 실사 자료를 위키로 만든다.
kwiki는 그 방법을 에이전트 스킬로 옮겼다. kwiki는 분야를 가리지 않게 규칙을 나눴다. kwiki는 점진 갱신과 훅을 더했다.
[NOTICE](NOTICE)와 [docs/design.md](docs/design.md)가 가져온 것과 바꾼 것을 적는다.

<a id="wiki"></a>
## 위키는 사실마다 출처와 기준 날짜를 남긴다

문서가 수십 개를 넘으면, 에이전트는 질문마다 원문을 다시 검색한다. 그 방식은 느리다. 그 방식은 문서끼리 어긋나는 곳도 놓친다.
위키는 에이전트가 문서를 한 번 읽어 정리한 결과다.

- **출처 줄.** 사실 줄마다 출처 줄이 붙는다. 출처 줄은 문서 이름과 기준 날짜를 적는다.
- **충돌.** 문서끼리 어긋나면, 에이전트는 양쪽을 `CONFLICT` 로 남긴다.
- **바뀐 값.** 값이 바뀌면, 에이전트는 옛 사실 줄을 `SUPERSEDED` 로 남긴다.

그래서 읽는 사람은 답의 근거 문서와 기준 날짜를 바로 본다.

위키 폴더는 아래 모양이다(기본 프로필).

```
wiki/
  _index.md          처음 읽는 안내 + 쪽 목록
  SKILL.md           이 위키 읽는 법
  escalations.md     사람이 꼭 봐야 할 항목
  entities/          대상 하나에 쪽 하나
  relations/         문서 하나에 쪽 하나: 관계
  metrics/           문서 하나에 쪽 하나: 수치
  open_questions/    문서 하나에 쪽 하나: 빈 곳
  .kwiki/            상태(대기열, 해시, 배치, 정규화본, 잠금)
```

사실 줄은 아래 모양이다.

```
- Permira 가 주당 $46.50 현금으로 인수를 제안함. [followup_note.md | 2024-09-09]
- SUPERSEDED (2024-09-09 까지): 제안가 주당 $44.00. [analyst_note.md | 2024-05-14]
```

<a id="install"></a>
## 설치는 명령 3개로 끝난다

kwiki는 파이썬 3.9 이상을 쓴다. 사용자는 다른 패키지를 설치하지 않는다.

1. 레포를 받는다.
2. `bin/` 폴더를 PATH 에 넣는다. 사용자가 이 줄을 셸 설정 파일에 넣으면, 다음 셸도 같은 PATH 를 쓴다.
3. 도움말로 설치를 확인한다.

```bash
git clone https://github.com/jkf87/kwiki ~/.claude/skills/kwiki
export PATH="$HOME/.claude/skills/kwiki/bin:$PATH"
kwiki --help
```

- Claude Code 는 `~/.claude/skills/kwiki/SKILL.md` 를 스킬로 읽는다.
- 레포를 다른 곳에 받았다면, 그 폴더를 `~/.claude/skills/kwiki` 로 링크한다.
- PATH 에 넣지 않았다면, `python3 ~/.claude/skills/kwiki/bin/kwiki …` 로 부른다.

스크립트는 txt, md, csv, docx, hwpx 를 그대로 읽는다.
`pdftotext`(poppler)가 있으면, 스크립트는 pdf 를 읽는다. `hwp5txt`(pyhwp)가 있으면, 스크립트는 hwp 를 읽는다.
도구가 없으면, 스크립트는 그 문서를 건너뛴다. `kwiki status` 가 건너뛴 까닭을 보인다.

그래서 설치가 끝나면 사용자는 추가 설정 없이 위키를 짓기 시작한다.

<a id="quickstart"></a>
## 사용자는 명령 2개와 말 한마디로 위키를 짓는다

스크립트가 빈 위키 폴더와 배치를 만든다. 그다음 에이전트가 위키를 채운다.

1. 빈 위키 폴더를 만든다: `kwiki init ~/notes/wiki --docs ~/notes/docs --profile generic`
2. 위키 폴더로 간다: `cd ~/notes/wiki`
3. 문서를 정규화하고 배치를 만든다: `kwiki sync`
4. Claude Code 에서 말한다: 「kwiki 스킬로 ~/notes/wiki 위키를 지어 줘」
5. 에이전트가 끝내면 상태를 본다: `kwiki status`
6. 형식을 검사한다: `kwiki lint`

에이전트는 `SKILL.md` 의 순서대로 문서를 읽고 위키를 채운다.
`kwiki status` 는 대기열, 배치, 건너뛴 문서, 잠금, 검사 요약을 보인다.

문서가 여러 폴더에 있으면, 사용자는 `--docs` 를 여러 번 준다. `--docs 이름=경로` 는 그 폴더에 이름을 붙인다.
`--include '이름:글롭'` 은 그 폴더에서 글롭에 맞는 파일만 문서로 본다. 이때 `source_id` 는 `이름/상대 경로` 가 된다.

```bash
kwiki init ~/agent-wiki --profile agent-memory \
  --docs claude=~/.claude/projects --include 'claude:*/memory/*.md' \
  --docs codex=~/.codex/memories --include 'codex:MEMORY.md'
```

스크립트는 문서를 정규화할 때 키·토큰 꼴의 값을 `[REDACTED:종류]` 로 가린다. 설정 `redact` 가 이 동작을 끈다.
`python3 scripts/secret_check.py <위키> --state` 는 위키와 정규화본에 남은 비밀 값의 수를 센다.

사용자는 질문을 평소처럼 한다. 사용자가 「위키에서 찾아서 답해 줘」라고 하면, 에이전트는 위키만 읽고 출처를 붙여 답한다.

위키를 계속 쓴다면, 사용자는 프로젝트 폴더에서 훅을 설치한다.

```bash
kwiki hooks install --wiki ~/notes/wiki
```

훅을 설치한 뒤에는 문서가 생기거나 바뀌면 훅이 그 문서를 대기열에 넣는다.
세션을 시작하면, 훅이 「대기열 N건」을 한 줄로 알린다.
사용자가 「위키 갱신해 줘」(또는 `kwiki sync`)라고 하면, 에이전트는 대기열의 문서만 위키에 반영한다.

그래서 사용자는 첫 위키를 지은 뒤에는 한마디로 위키를 최신으로 맞춘다.

<a id="stages"></a>
## 에이전트는 5단계로 위키를 짓고 고친다

에이전트는 extract, merge, resolve, analyze, organize 를 순서대로 한다.

- **지침.** 단계마다 지침 파일이 하나 있다. 에이전트는 단계를 시작할 때 그 지침을 읽는다.
- **나눠 하기.** extract 는 초안만 쓴다. 그래서 서브에이전트 여럿이 배치를 하나씩 맡아 동시에 한다.
- **쓰는 쪽.** 잠금을 잡은 에이전트 하나만 위키의 쪽을 쓴다. 이 규칙이 덮어쓰기를 막는다.

**Exhibit 1. 문서는 대기열과 배치를 거쳐 5단계를 순서대로 지난다**

```mermaid
flowchart LR
  D[문서 폴더] -->|훅 · kwiki scan| Q[대기열]
  Q -->|kwiki sync| B[배치]
  B --> E[extract<br>초안 쓰기]
  E --> M[merge<br>위키에 넣기]
  M --> R[resolve<br>열린 질문 풀기]
  R --> A[analyze<br>원문 대조]
  A --> O[organize<br>정리 · 색인]
  O --> W[위키]
```

출처: `SKILL.md`, `docs/design.md`

**Exhibit 2. 단계마다 하는 일과 지침이 따로 있다**

| 단계 | 하는 일 | 지침 |
|---|---|---|
| extract | 배치의 문서를 끝까지 읽고 `.kwiki/staging/` 에 초안을 쓴다. 배치마다 서브에이전트 하나가 맡을 수 있다 | `prompts/extract.md` |
| merge | 초안을 위키의 쪽에 넣는다. 같은 대상은 한 쪽에 모으고, 충돌과 바뀐 값을 표시한다. 잠금을 잡은 에이전트 하나만 한다 | `prompts/merge.md` |
| resolve | 열린 질문 가운데 값진 것부터 최대 10개를 위키와 원문에서 찾아 푼다 | `prompts/resolve.md` |
| analyze | 사실 줄을 원문과 대조하고, 문서 사이의 모순을 찾고, 사람이 볼 항목을 `escalations.md` 에 적는다 | `prompts/analyze.md` |
| organize | 중복된 쪽을 합치고, 큰 쪽을 나누고, 시작 안내와 색인을 만들고, 검사한다 | `prompts/organize.md` |
| 질문 답하기 | 읽기 전용이다. 사실마다 출처를 인용하고, 없으면 「자료에 없음」이라고 답한다 | `prompts/answer.md` |

출처: `SKILL.md`, `prompts/`

그래서 에이전트는 큰 자료에서도 읽는 일만 나누고, 쓰는 일은 한 곳에서 한다.

<a id="incremental"></a>
## kwiki는 바뀐 문서만 위키에 반영한다

문서는 계속 바뀐다. 그래서 kwiki는 위키를 매번 다시 짓지 않는다.

- **새 문서.** 스크립트가 새 문서를 배치로 만든다. 에이전트는 그 배치만 읽는다.
- **바뀐 문서.** 스크립트는 내용 해시로 바뀐 문서를 찾는다. 에이전트는 바뀐 값을 `SUPERSEDED` 로 남긴다.
- **지운 문서.** 에이전트는 사실 줄을 지우지 않는다. `kwiki retire` 가 출처 줄에 「출처 사라짐」을 붙인다.
- **사용자 결정.** 사용자가 충돌에서 값을 고르면 에이전트가 그 결정을 `decisions.md` 에 적는다. 다음 갱신은 이 파일을 읽는다. 그래서 닫은 충돌과 제외한 사실이 다시 들어오지 않는다.

그래서 문서가 1개 바뀌면 에이전트가 읽는 양도 문서 1개 분량이다.

<a id="hooks"></a>
## 훅은 대기열에 적기만 하고 모델 작업을 하지 않는다

Claude Code 가 훅을 실행한다. 훅은 바뀐 문서를 대기열에 적고 바로 끝난다.

- **대기열.** 에이전트가 문서 폴더에 문서를 쓰면, `PostToolUse` 훅이 대기열에 한 줄을 적는다.
- **알림.** 세션을 시작하면, 훅이 「위키가 있다, 대기열 N건」을 한 줄로 알린다.
- **설치.** `kwiki hooks install` 은 기존 `settings.json` 에 훅을 병합하고 백업을 남긴다.
- **고르기.** `--events post-tool-use,session-start` 는 고른 훅만 설치한다. `kwiki hooks show --diff` 는 바뀔 줄만 보인다.

**Exhibit 3. 훅은 대기열과 한 줄 알림만 만든다**

```mermaid
flowchart TD
  P[PostToolUse<br>에이전트가 문서를 씀] --> Q[대기열]
  S[SessionStart<br>세션 시작] --> F[빠른 훑기]
  U[UserPromptSubmit<br>사용자가 말을 보냄] --> F
  F --> Q
  S --> L[세션에 한 줄 알림]
  U --> L
  T[Stop · SessionEnd<br>답 끝 · 세션 끝] --> N[남은 대기열 표시]
  Q -->|사용자가 점진 갱신을 청함| K[kwiki sync<br>에이전트가 5단계 수행]
```

출처: `docs/hooks.md`

**Exhibit 4. 훅마다 하는 일은 한 가지다**

| 훅 | 하는 일 |
|---|---|
| `PostToolUse` (Write · Edit) | 에이전트가 문서 폴더에 문서를 쓰면 대기열에 한 줄을 적는다 |
| `SessionStart` | 빠른 훑기로 바뀐 문서를 대기열에 넣는다. 「위키가 있다, 대기열 N건」 한 줄을 세션에 알린다 |
| `UserPromptSubmit` | 같은 한 줄을 알린다. 빠른 훑기는 60초에 한 번 한다 |
| `Stop` · `SessionEnd` | 대기열이 남았으면 표시만 남긴다 |

출처: `docs/hooks.md`

[docs/hooks.md](docs/hooks.md)가 자세한 동작과 설정 예시를 적는다.

kwiki에는 대화 기록에서 사실을 뽑는 기능도 있다. 이 기능은 기본으로 꺼져 있다.
대화 기록에는 개인 정보가 그대로 들어 있다. 이 기능을 켜기 전에, 사용자는 [docs/hooks.md](docs/hooks.md)의 주의를 읽는다.

그래서 위키를 고치는 일은 사용자가 보는 세션에서만 일어난다.

<a id="profiles"></a>
## 프로필이 분야별 규칙을 맡는다

원본의 지침은 M&A 실사용이었다. kwiki는 공통 규칙(`prompts/core.md`)과 프로필을 나눴다.

**Exhibit 5. kwiki는 프로필 5개를 싣는다**

| 프로필 | 어떤 자료 |
|---|---|
| `generic` | 메모, 회의록, 보고서, 표가 섞인 폴더(기본) |
| `deal` | 인수·투자 실사 자료(원본의 관점) |
| `course` | 강의계획서, 슬라이드, 과제, 평가 기준, 공지 |
| `research` | 논문·기술 보고서 묶음 |
| `agent-memory` | 여러 에이전트의 메모리·규칙 파일. 에이전트끼리 다른 기억을 드러낸다 |

출처: `profiles/`

프로필은 마크다운 파일 하나다. 사용자는 프로필을 복사해 고친 뒤 `--profile 경로` 로 넘긴다.
[docs/profiles.md](docs/profiles.md)가 프로필을 만드는 방법을 적는다.

그래서 새 분야를 더할 때 사용자는 파일 하나만 쓴다.

<a id="other-agents"></a>
## 훅이 없는 에이전트는 AGENTS.md 조각과 kwiki sync 를 쓴다

Codex 같은 에이전트에는 훅이 없다. 사용자는 `AGENTS.md` 에 안내 조각을 넣고 `kwiki sync` 를 수동으로 실행한다.

```bash
kwiki agents-md --wiki ~/notes/wiki --write AGENTS.md
```

조각은 「질문은 위키부터」와 「문서를 바꿨으면 `kwiki sync`」를 말한다.
에이전트가 `SKILL.md` 와 `prompts/` 를 읽을 수 있으면, 위키를 짓고 고치는 절차는 같다.

그래서 훅이 없어도 스크립트는 바뀐 문서를 놓치지 않는다. 다만 사용자나 에이전트가 `kwiki sync` 를 실행해야 한다.

<a id="commands"></a>
## 스크립트의 명령은 상태를 바꾸는 일과 검사를 나눠 맡는다

**Exhibit 6. 명령마다 맡는 일이 하나씩 있다**

| 명령 | 하는 일 |
|---|---|
| `kwiki init <위키> --docs <폴더> --profile <이름\|파일>` | 빈 위키 폴더와 설정을 만든다. 다시 실행해도 기존 내용을 덮지 않는다 |
| `kwiki init … --docs 이름=경로 --include '이름:글롭' --exclude '이름:글롭'` | 문서 폴더에 이름을 붙이고, 글롭에 맞는 파일만 문서로 본다 |
| `kwiki init … --batch-docs N --batch-kb N` | 배치 하나의 문서 수와 크기 상한을 정한다 |
| `kwiki sync` | 바뀐 문서를 찾고, 정규화하고, 배치를 만들고, 할 일을 출력한다 |
| `kwiki scan [--quick]` · `kwiki ingest` | `sync` 의 앞 단계만 따로 한다 |
| `kwiki next [--agent 이름]` | 배치 하나를 집는다(JSON: 읽을 정규화본, 문서 슬러그, 바뀐 문서의 이전 판) |
| `kwiki done <배치> --stage extracted\|merged` | 배치의 단계를 기록한다 |
| `kwiki retire <배치>` | 지운 문서의 출처 줄에 「출처 사라짐」을 붙인다 |
| `kwiki merge-staged [--batch 배치] [--dry-run] [--report 경로]` | 새 문서 배치의 초안을 판단 없이 넣는다(같은 슬러그·정확한 별칭만 합침, read-back 검사) |
| `kwiki lock acquire\|release\|status` | 잠금을 잡고 푼다 |
| `kwiki status [--json]` | 지금 상태를 보인다 |
| `kwiki lint [--strict] [--json]` | 형식을 검사한다. 오류가 있으면 종료코드 1 을 낸다 |
| `kwiki index` | `_index.md` 의 목록을 다시 만든다(에이전트가 쓴 위쪽 안내는 그대로 둔다) |
| `kwiki slug <이름…>` | 이름을 슬러그로 바꾼다 |
| `kwiki eval --questions q.json --k 3 --prepare\|--score` | Recall^k 를 채점한다 |
| `kwiki hooks install\|uninstall\|show [--events 목록] [--diff]` | Claude Code 훅을 설치하고 제거한다. `--events` 는 훅을 고르고 `--diff` 는 바뀔 줄만 보인다 |
| `kwiki agents-md [--write AGENTS.md]` | 훅이 없는 에이전트용 안내 조각을 낸다 |

출처: `kwiki --help`

스크립트는 위키를 세 곳에서 순서대로 찾는다: `--wiki`, 환경변수 `KWIKI_WIKI`, 현재 폴더에서 위로 찾은 `.kwiki/`.

그래서 에이전트는 상태 파일을 손으로 고치지 않고 명령만 쓴다.

<a id="eval"></a>
## kwiki eval 은 답이 매번 맞는지를 Recall^k 로 센다

`kwiki eval` 은 Recall^k 를 낸다. Recall^k 는 에이전트가 채점 항목을 **k번 모두** 맞힌 비율이다.
에이전트는 같은 질문에 k번 따로 답한다. 그래서 이 값은 답이 회마다 달라지는지를 보인다.

```json
{"questions": [{"id": "q1", "question": "주당 인수가는 지금 얼마인가?",
  "key": [{"id": "q1.1", "text": "현재 $46.50", "match": ["46\\.50?"]},
          {"id": "q1.2", "text": "이전 값 $44.00 은 대체됨"}]}]}
```

1. 사람이 질문과 채점 항목을 쓴다.
2. `--prepare` 가 답안지(`answers/q1.run1.md` …)를 만든다.
3. 에이전트가 위키만 읽고 답을 쓴다.
4. `--score` 가 `match` 정규식으로 채점한다.

`match` 가 없는 항목은 판정 파일이 필요하다. 스크립트는 `answers/judgments.json` 을 읽는다.
판정 파일의 모양은 `{"q1.2": {"1": true, "2": true, "3": false}}` 이다. 스크립트는 이 항목을 「판정자 채점」으로 따로 센다.

그래서 사용자는 위키를 고친 뒤 같은 질문으로 답의 변화를 다시 센다.

<a id="test"></a>
## 작은 자료 시험에서 Claude Code 는 5단계와 훅을 끝까지 실행했다

작성자는 Claude Code(`claude -p`, `claude-sonnet-5-5`)로 문서 5~6개짜리 자료를 시험했다.
이 시험은 절차가 끝까지 실행되는지를 본다. 이 시험은 위키의 품질을 재지 않는다.

**Exhibit 7. Claude Code 는 작은 자료에서 짓기, 점진 갱신, 답하기를 끝냈다**

| 단계 | 결과 |
|---|---|
| 처음 짓기 (문서 4개) | 쪽 25개, `kwiki lint --strict` 오류 0 · 경고 0, 14턴 · 105초 |
| 에이전트가 문서 1개를 씀 | `PostToolUse` 훅이 대기열에 한 줄을 적음 |
| 새 세션에서 「위키 갱신해 줘」 | 새 문서 1개만 반영. 바뀐 제안가의 옛 사실 줄은 `SUPERSEDED` 로 남음. 15턴 · 69초 |
| 셸에서 docx 추가 · 문서 삭제 뒤 점진 갱신 | 세션 시작 훅이 둘 다 잡음. 지운 문서의 출처 줄에 「출처 사라짐」 표시. 15턴 · 54초 |
| 질문 2개 × 3회 (읽기 도구만) | 채점 항목 8개를 3회 모두 맞힘 |

출처: [examples/README.md](examples/README.md) (실제 시험 기록, 2026-12-02)

[examples/](examples/)에는 입력 문서, 시험 뒤의 위키, 질문, 답이 있다.
에이전트는 일부 단계를 줄였다. [examples/README.md](examples/README.md)가 그 관찰을 적는다.

사용자는 아래 명령으로 단위 시험과 개인 정보 검사를 실행한다. 단위 시험은 임시 폴더만 쓴다.

```bash
python3 -m unittest discover -s tests -v
python3 scripts/privacy_check.py .
```

그래서 이 기록은 「작은 자료에서 에이전트가 절차를 끝까지 실행한다」까지만 말한다.

<a id="limits"></a>
## 작성자는 점진 갱신의 정확도를 아직 확인하지 않았다

아래 항목은 이 판의 한계다.

- **점진 갱신.** 작성자는 점진 갱신의 정확도를 확인하지 않았다. 작성자는 점진 갱신한 위키와 다시 지은 위키를 비교하지 않았다. 점진 갱신을 거듭할 때 품질이 어떻게 변하는지도 작성자는 확인하지 않았다.
- **원본 벤치마크.** 작성자는 원본의 질문 21개 벤치마크를 재현하지 못했다. 원본 README 의 비교 수치를 이 스킬로 다시 낸 값은 없다.
- **참고 수치.** 아래 참고 수치는 앞서 만든 GLM API 이식판의 결과다. 이식판은 원본 노트북의 흐름을 파이썬 스케줄러와 GLM API 로 옮긴 것이다. 참고 수치는 이 스킬의 측정값이 **아니다.**
- **품질.** 위키의 품질은 에이전트의 모델에 달려 있다. 품질은 에이전트가 지침을 지키는 정도에도 달려 있다.
- **검사 범위.** `kwiki lint` 는 형식만 본다. `kwiki lint` 는 출처 줄이 가리키는 원문에 그 사실이 있는지 보지 않는다.
- **merge 속도.** 에이전트 하나가 merge 를 차례로 한다. 문서가 아주 많으면 merge 가 느리다.
- **빠른 훑기.** 훅의 빠른 훑기는 크기와 수정 시각만 본다. 둘 다 그대로이고 내용만 바뀐 문서는 `kwiki sync` 가 찾는다.
- **오피스 파일.** 스크립트는 docx 와 hwpx 에서 글만 꺼낸다. 스크립트는 그림, 표의 배치, 머리말, 꼬리말을 버린다. 스캔한 pdf 에서는 글이 나오지 않는다.
- **비용.** 에이전트가 읽는 양이 곧 비용이다. 스크립트는 비용을 세거나 막지 않는다.
- **운영체제.** 작성자는 macOS 에서 시험했다. 작성자는 윈도우에서 확인하지 않았다.

그래서 중요한 판단에 쓰는 위키는 사람이 원문과 다시 대조한다.

<a id="reference"></a>
## 참고 수치는 GLM 이식판의 결과이고 이 스킬의 결과가 아니다

GLM 이식판은 원본 퀵스타트의 core 자료를 위키로 지었다. core 자료는 공시 8개와 합성 문서 2개이고 약 2.8 MB 다.
방법이 같은 계열이어서 작성자는 이 값을 참고로만 둔다.

**Exhibit 8. GLM 이식판은 core 자료에서 154.8분에 쪽 251개를 지었다 (이 스킬의 측정값이 아니다)**

| 항목 | 값 |
|---|---|
| 위키의 쪽 수 | 251 |
| 빌드 시간 | 154.8분 (9,288초) |
| 100 KB 를 넘는 쪽 | 0 |

출처: 앞선 GLM API 이식판의 실험 기록(이 레포에 없음)

**Exhibit 9. GLM 이식판의 위키 답은 Recall^3 92.31% 였다 (이 스킬의 측정값이 아니다)**

| 방식 | Recall^1 | Recall^2 | Recall^3 |
|---|---|---|---|
| GLM-5.3-Flash, 위키를 읽고 답함 | 38/39 (97.44%) | 37/39 (94.87%) | 36/39 (92.31%) |
| GLM-5.4, 원문을 검색해 답함 | 38/39 (97.44%) | 38/39 (97.44%) | 37/39 (94.87%) |
| Claude Haiku 5.5, 원문 검색 | 37/39 (94.87%) | 35/39 (89.74%) | 34/39 (87.18%) |
| Claude Sonnet 5.5, 원문 검색 | 32/39 (82.05%) | 32/39 (82.05%) | 32/39 (82.05%) |
| Claude Opus 5.5, 원문 검색 | 37/39 (94.87%) | 34/39 (87.18%) | 33/39 (84.62%) |
| Claude Fable 5.2, 원문 검색 | 35/39 (89.74%) | 35/39 (89.74%) | 34/39 (87.18%) |

출처: 앞선 GLM API 이식판의 실험 기록(이 레포에 없음). 같은 core 자료, 질문 6개·채점 항목 39개, 3번씩 답함

- 이 기준은 원본의 질문 21개와 다르다. 채점자는 한 명(Codex)이었다.
- 위키 쪽 수치에는 위 빌드 시간이 들어 있지 않다.
- 질문이 6개뿐이다. 그래서 한두 항목 차이로 순서가 바뀐다.

그래서 이 표는 방법의 가능성만 보이고, kwiki의 성능은 보이지 않는다.

<a id="license"></a>
## kwiki는 MIT 라이선스를 따른다

kwiki의 라이선스는 MIT 다. [NOTICE](NOTICE)가 원본에서 가져온 부분의 출처와 바꾼 점을 적는다.

---

## English summary

kwiki is a skill for coding agents. The agent makes a Markdown wiki from a folder of documents. The agent then keeps the wiki up to date.

- **The agent reads and writes.** The agent reads the documents and writes the wiki. No separate program calls a model API. Claude Code is the primary agent. Codex and other agents use an `AGENTS.md` snippet.
- **The script does mechanical tasks only.** The `kwiki` script normalizes documents and finds changed documents by hash. The script also makes batches, keeps a queue, sets locks, does a lint check, makes the index, and calculates Recall^k. The script uses Python 3.9 or later and only the standard library.
- **The agent does five stages in sequence.** The stages are extract, merge, resolve, analyze, and organize. In the extract stage, subagents can write drafts in parallel. In the merge stage, one agent with the lock writes the wiki. In the resolve stage, the agent answers a maximum of 10 open questions. The instructions are in `prompts/`. The domain rules are in `profiles/` (`generic`, `deal`, `course`, `research`).
- **Each fact line has a source tag.** The source tag is `[source_id | as-of]`. If two documents disagree, the agent keeps the two values as `CONFLICT`. If a value changes, the agent keeps the old value as `SUPERSEDED`. If a user deletes a document, the script marks the related fact lines. The script does not remove the fact lines. If the wiki has no answer, the agent says that the answer is not in the material.
- **The hooks do no model work.** `kwiki hooks install` installs the Claude Code hooks. The hooks put changed documents in the queue. The hooks also give a one-line reminder to the session.

kwiki uses the method of the Anthropic knowledge-wiki quickstart (MIT, commit 4a4224b). `NOTICE` and `docs/design.md` show the kept parts and the changed parts.

Limits:

- The author did not measure the accuracy of incremental updates.
- The author did not do the original 21-question benchmark again.
- The reference numbers in this README come from an earlier GLM API port of the notebook. They do not come from this skill.
- The prompts and most of the documentation are in Korean. `kwiki init --lang en` changes the script output and the hook text to English. This option does not translate the prompts.
