# 실제로 돌려 본 기록

작은 자료로 흐름이 처음부터 끝까지 도는지 본 기록입니다. 위키의 품질이나 점진 갱신의 정확도를 잰 것은 아닙니다.

## 조건

| | |
|---|---|
| 날짜 | 2026-12-02 |
| 에이전트 | Claude Code 2.1.334, `claude -p`(비대화형), 모델 `claude-sonnet-5-5` |
| 설정 | 프로젝트 설정만 읽음(`--setting-sources project`). 스킬은 프로젝트의 `.claude/skills/kwiki`, 훅은 `kwiki hooks install` 로 프로젝트 `.claude/settings.json` 에 설치 |
| 도구 | 짓고 고치는 단계: Bash · Read · Write · Edit · Glob · Grep · Skill · Agent. 답하는 단계: Read · Grep · Glob 만 |
| 프로필 | `generic` |
| 운영체제 | macOS |

단계마다 새 세션입니다. 앞 세션의 기억은 없고, 이어지는 것은 위키 폴더와 `.kwiki/` 상태뿐입니다.

## 자료

`squarespace-mini/docs/` 에 있습니다.

| 파일 | 무엇 | 출처 |
|---|---|---|
| `analyst_note_synthetic.md` | 합성 분석 노트(2024-05-14) | 원본 퀵스타트 `example_data/` (MIT) |
| `data_provider_extract.csv` | 합성 데이터 제공사 표 5행 | 원본 퀵스타트 `example_data/` (MIT) |
| `quickstart_readme.md` | 원본 퀵스타트의 README | 원본 퀵스타트 (MIT) |
| `quickstart_skill.md` | 원본 퀵스타트의 skill.md | 원본 퀵스타트 (MIT) |
| `followup_note_synthetic.md` | 3단계에서 더한 후속 노트. 제안가를 $44.00 에서 $46.50 로 바꿈 | 이 시험용으로 쓴 합성 문서 |
| (`analyst_note.docx`) | 4단계에서 더한 Word 판 노트 | 원본 퀵스타트 `example_data/`. 이 레포에는 넣지 않음 |

## 단계와 결과

준비(사람이 함): `kwiki init wiki --docs docs --profile generic`, `kwiki hooks install --wiki wiki`.

| 단계 | 세션에 한 말 (`squarespace-mini/prompts/`) | 결과 | 턴 | 시간 | 비용(CLI 표시) |
|---|---|---|---:|---:|---:|
| 1. 처음 짓기 | 「kwiki 스킬로 ./wiki 위키를 지어 줘…」 | 문서 4개 → 배치 1개 → 쪽 25개(entities 14, 문서별 파일 11)와 루트 파일 3개. `kwiki lint --strict` 오류 0 · 경고 0 | 14 | 105초 | $0.44 |
| 2. 문서 쓰기 | 「…Write 도구로 docs/followup_note_synthetic.md 에 저장해 줘. 위키 갱신은 하지 마」 | `PostToolUse` 훅이 대기열에 한 줄(`kind: new`, `via: hook`). `Stop` 훅이 `.kwiki/pending` 표시 | 3 | 6초 | $0.06 |
| 3. 점진 갱신 | 「위키 갱신해 줘.」 | 세션 시작 훅이 「대기열 1건」을 알림 → 새 문서 1개만 처리. 새 파일 4개, 고친 파일 8개. 옛 제안가 줄은 지워지지 않고 `SUPERSEDED (2024-09-09 까지)` 로 남음. lint 오류 0 · 경고 0 | 15 | 69초 | $0.36 |
| 4. 밖에서 바꾼 뒤 갱신 | (셸에서 docx 를 복사해 넣고 `quickstart_skill.md` 를 지운 뒤) 「위키 갱신해 줘.」 | 세션 시작 훅의 빠른 훑기가 둘 다 대기열에 넣음. docx 는 글만 꺼내 반영(같은 사실에는 출처를 이어 붙임). 지운 문서는 `kwiki retire` 로 22줄의 출처에 「출처 사라짐 2026-12-02」 표시. manifest: `gone` 1, `done` 5. lint 오류 0 · 경고 0 | 15 | 54초 | $0.31 |
| 5. 질문 2개 × 3회 | `q.json` 의 질문을 그대로. 세션 6개, 읽기 도구만 | 채점 항목 8개를 3회 모두 맞힘(Recall^3 8/8). 답하는 동안 위키 파일은 바뀌지 않음 | 7~12 | 16~21초 | 답마다 $0.37~0.44 |

비용은 Claude Code 가 세션 끝에 보고한 `total_cost_usd` 이고, 전부 더하면 약 $3.5 입니다.

3단계 앞뒤로 `entities/squarespace.md` 의 같은 자리:

```
(앞) - [[entities/permira]] 가 주당 $44.00 전액 현금으로 인수를 제안함. … [analyst_note_synthetic.md | 2024-05-14]

(뒤) - [[entities/permira]] 가 인수 제안가를 주당 $44.00 에서 $46.50 로 올림(전액 현금). [followup_note_synthetic.md | 2024-09-09]
     - SUPERSEDED (2024-09-09 까지): [[entities/permira]] 가 주당 $44.00 전액 현금으로 인수를 제안함. … [analyst_note_synthetic.md | 2024-05-14]
```

## 남긴 것

| 경로 | 무엇 |
|---|---|
| `squarespace-mini/wiki/` | 4단계가 끝난 뒤의 위키(`.kwiki/` 는 뺌. 원문 사본과 경로가 들어 있어서) |
| `squarespace-mini/q.json` | 질문 2개와 채점 항목 8개(정규식) |
| `squarespace-mini/answers/` | 답 6개(`q1.run1.md` …) |
| `squarespace-mini/prompts/` | 1~4단계에서 세션에 준 말 |

채점을 다시 해 보려면:

```bash
cd examples/squarespace-mini
kwiki init /tmp/w --docs docs >/dev/null      # eval 은 위키 설정이 있어야 돌아서, 빈 위키를 하나 만든다
kwiki --wiki /tmp/w eval --questions q.json --k 3 --answers answers --score
```

## 보면서 알게 된 것

- 에이전트가 단계를 줄였습니다. 1단계에서는 「열린 질문이 모두 문서에 답이 없는 것」이라며 resolve 를 건너뛰었고 analyze 는 숫자 대조만 했다고 보고했습니다. 4단계에서는 새 문서가 기존 노트와 같은 내용이라며 resolve 와 analyze 를 하지 않았습니다. 건너뛴 것을 숨기지는 않았습니다. 문서가 많은 자료에서는 이 판단이 맞지 않을 수 있습니다.
- 3단계 뒤 `.kwiki/staging/` 의 초안 폴더가 지워지지 않고 남았습니다. 동작에는 영향이 없습니다.
- `escalations.md` 에서 에이전트가 `$` 를 `\$` 로 적었습니다. 읽는 데는 문제가 없지만 다른 쪽과 표기가 다릅니다.
- 4단계의 docx 는 이미 있던 노트와 같은 내용이라 「같은 사실에 출처 잇기」만 확인됐습니다. docx 에만 있는 사실을 뽑는 경우는 보지 못했습니다.
- 질문과 채점 항목은 시험을 준비한 쪽이 썼고 정규식으로만 채점했습니다. 문항이 2개뿐입니다. 8/8 은 「이 자료에서 이 두 질문에는 답이 흔들리지 않았다」까지만 말해 줍니다.
- 문서가 5~6개, 합쳐 20 KB 남짓인 자료입니다. 서브에이전트로 배치를 나누는 길, 100 KB 를 넘는 쪽을 나누는 길, 잠금이 겹치는 경우는 이 기록에 없습니다(잠금·배치·재개는 `tests/` 의 단위 시험으로만 확인).
