# kwiki

문서 폴더를 출처가 붙은 마크다운 지식 위키로 만들고, 문서가 바뀌면 바뀐 만큼만 고치는 에이전트 스킬입니다.

- 위키를 짓고 고치는 일은 **지금 쓰는 에이전트**(Claude Code, Codex 등)가 자기 도구로 합니다. 모델 API 를 따로 부르는 프로그램이 아닙니다.
- 딸린 스크립트 `kwiki` 는 기계적인 일만 합니다: 문서 정규화, 바뀐 문서 찾기, 배치, 대기열, 잠금, 검사, 색인.
- 결과는 평범한 마크다운 폴더입니다. 어떤 에이전트든 읽기 전용으로 열어 출처를 인용해 답할 수 있습니다.

방법은 Anthropic 의 [knowledge-wiki 퀵스타트](https://github.com/anthropics/claude-quickstarts/tree/main/managed-agents/knowledge-wiki)(MIT)에서 가져왔습니다. 원본은 Managed Agents API 로 에이전트 여럿을 띄워 M&A 실사 자료를 위키로 만드는 노트북입니다. kwiki 는 그 방법을 에이전트 스킬로 옮기고, 분야를 가리지 않게 나누고, 점진 갱신과 훅을 더했습니다. 무엇을 가져오고 무엇을 바꿨는지는 [NOTICE](NOTICE)와 [docs/design.md](docs/design.md)에 있습니다.

## 왜

문서가 수십 개를 넘으면 에이전트가 질문마다 원문을 다시 뒤지는 것이 느리고, 문서끼리 어긋나는 곳을 놓칩니다. 위키는 한 번 읽어 정리해 둔 것입니다. 사실마다 어느 문서의 언제 기준인지가 붙어 있고, 문서끼리 어긋나면 `CONFLICT`, 값이 바뀌었으면 `SUPERSEDED` 로 남습니다.

문서는 계속 바뀝니다. 그래서 매번 다시 짓지 않고, 새로 생긴 문서·바뀐 문서·지운 문서만 처리합니다.

## 설치

파이썬 3.9 이상이 필요합니다. 따로 설치할 패키지는 없습니다.

```bash
git clone https://github.com/jkf87/kwiki ~/.claude/skills/kwiki
export PATH="$HOME/.claude/skills/kwiki/bin:$PATH"   # 셸 설정 파일에 넣어 두면 편합니다
kwiki --help
```

Claude Code 는 `~/.claude/skills/kwiki/SKILL.md` 를 스킬로 읽습니다. 다른 곳에 받았다면 그 폴더를 `~/.claude/skills/kwiki` 로 링크하세요. PATH 에 넣지 않고 `python3 ~/.claude/skills/kwiki/bin/kwiki …` 로 불러도 됩니다.

pdf 는 `pdftotext`(poppler), hwp 는 `hwp5txt`(pyhwp)가 있을 때만 읽습니다. 없으면 그 문서는 건너뛰고 `kwiki status` 에 까닭이 보입니다. txt · md · csv · docx · hwpx 는 그대로 됩니다.

## 3분 시작

```bash
kwiki init ~/notes/wiki --docs ~/notes/docs --profile generic   # 뼈대 만들기
cd ~/notes/wiki
kwiki sync                                                       # 정규화 · 배치 · 할 일 출력
```

이제 에이전트에게 맡깁니다. Claude Code 에서:

```
kwiki 스킬로 ~/notes/wiki 위키를 지어 줘
```

에이전트가 `SKILL.md` 의 순서대로 문서를 읽고 위키를 채웁니다. 끝나면:

```bash
kwiki status          # 대기열 · 배치 · 건너뛴 문서 · 잠금 · 검사 요약
kwiki lint            # 형식 검사
```

질문은 평소처럼 하면 됩니다. 「위키에서 찾아서 답해 줘」라고 하면 에이전트가 위키만 읽고 출처를 붙여 답합니다.

계속 쓸 위키라면 프로젝트 폴더에서 훅을 설치합니다.

```bash
kwiki hooks install --wiki ~/notes/wiki
```

그 뒤로는 문서 폴더에 파일이 생기거나 바뀌면 대기열에 쌓이고, 세션을 시작할 때 「대기열 N건」이 한 줄로 보입니다. 「위키 갱신해 줘」(또는 `kwiki sync`)라고 하면 그만큼만 반영됩니다.

## 어떻게 돌아가나

```
문서 폴더 ──(훅 · kwiki scan)──▶ 대기열 ──(kwiki sync)──▶ 배치
                                                          │
   extract ─▶ merge ─▶ resolve ─▶ analyze ─▶ organize  ◀──┘   ← 에이전트가 하는 일
   초안 쓰기   위키에    열린 질문   원문 대조    정리·색인
  (staging)   넣기      풀기       문서 사이 견주기
```

| 단계 | 하는 일 | 지침 |
|---|---|---|
| extract | 배치의 문서를 끝까지 읽고 `.kwiki/staging/` 에 초안. 배치마다 서브에이전트 하나씩 나눠 할 수 있음 | `prompts/extract.md` |
| merge | 초안을 위키 본문에 넣기. 같은 대상은 한 쪽에, 충돌과 바뀐 값은 표시. 잠금을 잡은 에이전트 하나만 | `prompts/merge.md` |
| resolve | 열린 질문 가운데 값진 것부터 최대 10개를 위키와 원문에서 찾아 풀기 | `prompts/resolve.md` |
| analyze | 위키 줄을 원문과 대조, 문서 사이 모순 찾기, 사람이 볼 항목을 `escalations.md` 에 | `prompts/analyze.md` |
| organize | 중복 쪽 합치기, 큰 쪽 나누기, 시작 지도와 색인, 검사 | `prompts/organize.md` |
| 질문 답하기 | 읽기 전용. 사실마다 출처 인용, 없으면 「자료에 없음」 | `prompts/answer.md` |

위키 폴더는 이렇게 생깁니다(기본 프로필).

```
wiki/
  _index.md          처음 여는 지도 + 쪽 목록
  SKILL.md           이 위키 읽는 법
  escalations.md     사람이 꼭 봐야 할 항목
  entities/          대상 하나에 쪽 하나
  relations/         문서 하나에 파일 하나: 관계
  metrics/           문서 하나에 파일 하나: 수치
  open_questions/    문서 하나에 파일 하나: 빈 곳
  .kwiki/            상태(대기열, 해시, 배치, 정규화본, 잠금)
```

사실 한 줄은 이런 모양입니다.

```
- Permira 가 주당 $46.50 현금으로 인수를 제안함. [followup_note.md | 2024-09-09]
- SUPERSEDED (2024-09-09 까지): 제안가 주당 $44.00. [analyst_note.md | 2024-05-14]
```

## 훅 (Claude Code)

| 훅 | 하는 일 |
|---|---|
| `PostToolUse` (Write · Edit) | 에이전트가 문서 폴더에 파일을 쓰면 대기열에 한 줄 |
| `SessionStart` | 문서 폴더를 빠르게 훑어 달라진 파일을 대기열에. 「위키가 있다, 대기열 N건」 한 줄을 세션에 알림 |
| `UserPromptSubmit` | 같은 한 줄. 훑기는 60초에 한 번 |
| `Stop` · `SessionEnd` | 대기열이 남았으면 표시만 |

훅 안에서는 모델 작업을 하지 않습니다. 대기열에 적기만 하고 바로 끝납니다. 설치는 기존 `settings.json` 에 병합하고 백업을 남깁니다. 자세한 동작과 설정 예시는 [docs/hooks.md](docs/hooks.md).

대화 기록에서 사실을 뽑는 기능도 있지만 기본은 꺼져 있습니다. 대화 기록에는 개인 정보가 그대로 들어 있으니 켜기 전에 [docs/hooks.md](docs/hooks.md)의 주의를 읽어 주세요.

## 프로필

원본 지시문은 M&A 실사용이었습니다. kwiki 는 공통 규칙(`prompts/core.md`)과 분야 프로필로 나눴습니다.

| 프로필 | 어떤 자료 |
|---|---|
| `generic` | 메모, 회의록, 보고서, 표가 섞인 폴더(기본) |
| `deal` | 인수·투자 실사 자료(원본의 관점) |
| `course` | 강의계획서, 슬라이드, 과제, 평가 기준, 공지 |
| `research` | 논문·기술 보고서 묶음 |

프로필은 마크다운 파일 하나입니다. 복사해 고친 뒤 `--profile 경로` 로 넘기면 됩니다. [docs/profiles.md](docs/profiles.md).

## Codex 와 다른 에이전트

훅이 없는 에이전트는 `AGENTS.md` 에 안내 조각을 넣고 `kwiki sync` 를 손으로 돌립니다.

```bash
kwiki agents-md --wiki ~/notes/wiki --write AGENTS.md
```

조각은 「질문은 위키부터」, 「문서를 바꿨으면 `kwiki sync`」를 말합니다. 에이전트가 `SKILL.md` 와 `prompts/` 를 읽을 수 있으면 짓고 고치는 절차는 같습니다.

## 명령

| 명령 | 하는 일 |
|---|---|
| `kwiki init <위키> --docs <폴더> --profile <이름\|파일>` | 뼈대와 설정 만들기. 다시 돌려도 기존 내용을 덮지 않음 |
| `kwiki sync` | 바뀐 문서 찾기 → 정규화 → 배치 → 할 일 출력 |
| `kwiki scan [--quick]` · `kwiki ingest` | `sync` 의 앞 단계만 따로 |
| `kwiki next [--agent 이름]` | 배치 하나 집기(JSON: 읽을 정규화본, 문서 슬러그, 바뀐 문서의 이전 판) |
| `kwiki done <배치> --stage extracted\|merged` | 배치 단계 기록 |
| `kwiki retire <배치>` | 지운 문서의 출처에 「출처 사라짐」 표시 |
| `kwiki lock acquire\|release\|status` | 위키 본문 쓰기 잠금 |
| `kwiki status [--json]` | 지금 상태 |
| `kwiki lint [--strict] [--json]` | 형식 검사. 오류가 있으면 종료코드 1 |
| `kwiki index` | `_index.md` 의 목록 다시 만들기(손으로 쓴 위쪽 지도는 그대로) |
| `kwiki slug <이름…>` | 이름을 슬러그로 |
| `kwiki eval --questions q.json --k 3 --prepare\|--score` | Recall^k 채점 |
| `kwiki hooks install\|uninstall\|show` | Claude Code 훅 |
| `kwiki agents-md [--write AGENTS.md]` | 훅 없는 에이전트용 안내 조각 |

위키는 `--wiki`, 환경변수 `KWIKI_WIKI`, 현재 폴더에서 위로 찾은 `.kwiki/` 순으로 정해집니다.

### 답의 품질 재 보기

`kwiki eval` 은 Recall^k 를 냅니다. 같은 질문을 k번 따로 답하게 하고, 채점 항목을 **k번 모두** 맞힌 비율입니다. 한 번 맞히는 것보다 매번 맞히는지를 봅니다.

```json
{"questions": [{"id": "q1", "question": "주당 인수가는 지금 얼마인가?",
  "key": [{"id": "q1.1", "text": "현재 $46.50", "match": ["46\\.50?"]},
          {"id": "q1.2", "text": "이전 값 $44.00 은 대체됨"}]}]}
```

질문과 채점 항목은 사람이 줍니다. `--prepare` 가 답안지(`answers/q1.run1.md` …)를 만들고, 에이전트가 위키만 읽고 답을 씁니다. `--score` 는 `match` 정규식으로 채점합니다. `match` 가 없는 항목은 `answers/judgments.json`(`{"q1.2": {"1": true, "2": true, "3": false}}`)을 읽어 「판정자 채점」으로 따로 셉니다.

## 시험

```bash
python3 -m unittest discover -s tests -v     # 단위 시험(임시 폴더 안에서만 돎)
python3 scripts/privacy_check.py .           # 개인 정보 검사
```

실제로 돌려 본 기록은 [examples/](examples/)에 있습니다.

| 단계 | 결과 |
|---|---|
| 처음 짓기 (문서 4개) | 쪽 25개, `kwiki lint --strict` 오류 0 · 경고 0, 14턴 · 105초 |
| 에이전트가 문서 하나를 씀 | `PostToolUse` 훅이 대기열에 한 줄 |
| 새 세션에서 「위키 갱신해 줘」 | 새 문서 1개만 반영. 바뀐 제안가의 옛 줄은 `SUPERSEDED` 로 남음. 15턴 · 69초 |
| 셸에서 docx 추가 · 문서 삭제 뒤 갱신 | 세션 시작 훅이 둘 다 잡음. 지운 문서의 출처에 「출처 사라짐」 표시. 15턴 · 54초 |
| 질문 2개 × 3회 (읽기 도구만) | 채점 항목 8개를 3회 모두 맞힘 |

Claude Code(`claude -p`, `claude-sonnet-5-5`)에서 문서 5~6개짜리 작은 자료로 돌린 기록입니다. 흐름이 도는지 본 것이고 품질을 잰 것은 아닙니다. 에이전트가 일부 단계를 줄인 것 같은 관찰도 [examples/README.md](examples/README.md)에 적었습니다.

## 한계

- **점진 갱신의 정확도는 재지 않았습니다.** 문서를 하나씩 더해 갱신한 위키가 처음부터 다시 지은 위키와 얼마나 같은지, 갱신을 거듭하면 품질이 어떻게 변하는지는 모릅니다. `examples/` 의 기록은 작은 자료로 흐름이 도는지 본 것입니다.
- **원본의 21문항 벤치마크는 재현하지 못했습니다.** 원본 README 의 비교 수치를 이 스킬에 대해 다시 낸 것이 없습니다.
- 아래 「참고 수치」는 **앞서 만든 GLM API 이식판**(원본 노트북의 흐름을 파이썬 스케줄러와 GLM API 로 옮긴 것)의 결과입니다. 이 에이전트 모드 스킬의 측정값이 **아닙니다.** 방법이 같은 계열이라 참고로만 둡니다.
- 위키의 품질은 돌리는 에이전트의 모델과 그 에이전트가 지침을 얼마나 지키느냐에 달려 있습니다. `kwiki lint` 는 형식만 봅니다. 출처 줄이 가리키는 원문에 그 사실이 정말 있는지는 보지 않습니다.
- merge 는 한 에이전트가 차례로 합니다. 문서가 아주 많으면 여기가 느립니다.
- 훅의 빠른 훑기는 크기와 수정 시각만 봅니다. 둘 다 그대로인 채 내용만 바뀐 파일은 `kwiki sync` 를 돌려야 잡힙니다.
- docx · hwpx 는 글만 꺼냅니다. 그림, 표의 배치, 머리말·꼬리말은 버려집니다. 스캔한 pdf 는 글이 나오지 않습니다.
- 읽는 양이 곧 비용입니다. 스크립트는 비용을 세거나 막지 않습니다.
- macOS 에서 시험했습니다. 윈도우에서는 돌려 보지 않았습니다.

### 참고 수치 (GLM API 이식판, 이 스킬의 결과 아님)

원본 퀵스타트의 core 자료(공시 8개 + 합성 문서 2개, 약 2.8 MB)를 GLM 이식판으로 지은 결과입니다.

| 항목 | 값 |
|---|---|
| 위키 파일 수 | 251 |
| 빌드 시간 | 154.8분 (9,288초) |
| 100 KB 를 넘는 위키 파일 | 0 |

같은 자료에 6문항·39개 채점 항목으로 3번씩 답하게 한 Recall^k 입니다. 원본의 21문항과는 다른 기준이고, 채점자는 한 명(Codex)이었습니다.

| 방식 | Recall^1 | Recall^2 | Recall^3 |
|---|---|---|---|
| GLM-5.3-Flash, 위키를 읽고 답함 | 38/39 (97.44%) | 37/39 (94.87%) | 36/39 (92.31%) |
| GLM-5.4, 원문을 검색해 답함 | 38/39 (97.44%) | 38/39 (97.44%) | 37/39 (94.87%) |
| Claude Haiku 5.5, 원문 검색 | 37/39 (94.87%) | 35/39 (89.74%) | 34/39 (87.18%) |
| Claude Sonnet 5.5, 원문 검색 | 32/39 (82.05%) | 32/39 (82.05%) | 32/39 (82.05%) |
| Claude Opus 5.5, 원문 검색 | 37/39 (94.87%) | 34/39 (87.18%) | 33/39 (84.62%) |
| Claude Fable 5.2, 원문 검색 | 35/39 (89.74%) | 35/39 (89.74%) | 34/39 (87.18%) |

위키 쪽 수치에는 위 빌드 시간이 들어 있지 않습니다. 문항이 6개뿐이라 한두 항목 차이로 순서가 바뀝니다.

## 라이선스

MIT. 원본에서 가져온 부분의 출처와 바꾼 점은 [NOTICE](NOTICE)에 있습니다.

---

## English summary

kwiki is an agent skill that turns a folder of documents into a provenance-tagged Markdown knowledge wiki and keeps it up to date incrementally.

- **The agent does the reading and writing** (Claude Code first; Codex and others via an `AGENTS.md` snippet). There is no separate orchestrator calling a model API.
- **The bundled `kwiki` script is mechanical only**: normalizing documents, hashing to find new/changed/deleted files, batching, a queue, locks, lint, index, Recall^k scoring. Python 3.9+, standard library only.
- **Stages**: extract (drafts in a staging area, parallelizable) → merge (one writer, under a lock) → resolve (up to 10 open questions) → analyze (verify against sources, cross-document conflicts) → organize (dedupe, split, index, lint). Instructions live in `prompts/`; domain specifics live in `profiles/` (`generic`, `deal`, `course`, `research`).
- **Every fact carries `[source_id | as-of]`.** Disagreements stay as `CONFLICT`, changed values stay as `SUPERSEDED`, facts whose source file was deleted are marked rather than removed, and answers say "not in the material" instead of guessing.
- **Claude Code hooks** (`kwiki hooks install`) only enqueue changed files and inject a one-line reminder; no model work runs inside a hook.

The method is adapted from Anthropic's knowledge-wiki quickstart (MIT, commit 4a4224b); see `NOTICE` and `docs/design.md` for what was kept and changed.

Limits: the accuracy of incremental updates has not been measured; the original 21-question benchmark was not reproduced; the reference numbers above come from an earlier GLM API port of the notebook, not from this skill. Most documentation and all prompts are in Korean; `kwiki init --lang en` switches script output and injected hook text to English, but the prompts themselves are not translated.
