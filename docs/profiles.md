# 프로필

프로필은 「이 분야에서 무엇을 뽑고 어떻게 적는지」를 적은 마크다운 파일 하나다. 공통 규칙(`prompts/core.md`)은 그대로 두고, 분야마다 달라지는 것만 프로필에 둔다.

| 프로필 | 어떤 자료 |
|---|---|
| `generic` | 분야를 가리지 않는 기본. 메모, 회의록, 보고서, 표 |
| `deal` | 인수·투자 실사 자료. 원본 퀵스타트의 관점 |
| `course` | 강의계획서, 슬라이드, 과제 안내, 평가 기준, 공지 |
| `research` | 논문·기술 보고서 묶음 |
| `agent-memory` | 여러 코딩 에이전트의 메모리·규칙 파일. 문서 루트 이름(`claude/…`, `codex/…`)이 「누구의 기억인지」를 말한다. `--docs 이름=경로 --include` 와 함께 쓴다 |

`kwiki init <위키> --docs <폴더> --profile <이름 또는 파일 경로>` 가 프로필을 위키의 `.kwiki/profile.md` 로 복사한다. 에이전트는 단계마다 `prompts/core.md` 다음에 이 사본을 읽는다. 사본이므로 위키마다 따로 고쳐도 된다.

## 프로필 파일의 모양

```
---
name: mylab
description: 한 줄 설명
fact_dirs: [entities, relations, metrics]
other_dirs: [open_questions]
root_files: [_index.md, escalations.md, SKILL.md]
required_frontmatter: [title, type, updated]
page_types: [entity, person, experiment, relation, metric, question]
---
본문
```

| 키 | 뜻 | 스크립트가 쓰는 곳 |
|---|---|---|
| `fact_dirs` | 사실을 담는 폴더. 모든 쪽에 출처 줄이 있어야 한다 | `init` 이 폴더를 만들고, `lint` 가 출처·frontmatter·중복을 검사 |
| `other_dirs` | 그 밖의 폴더(질문 등). 출처 검사는 하지 않는다 | `init`, `lint`(링크·frontmatter·슬러그) |
| `root_files` | 위키 루트의 고정 파일 | `lint` 의 frontmatter 검사와 `index` 목록에서 제외 |
| `required_frontmatter` | 쪽마다 있어야 하는 키 | `lint` (d) |
| `page_types` | `type` 에 쓸 값 | 에이전트가 읽는다 |

frontmatter 는 납작한 `key: value` 와 한 줄 목록만 쓴다(스크립트가 표준 라이브러리만 쓰기 때문에 YAML 전체를 읽지 않는다).

## 본문에 쓸 것

기존 프로필이 같은 구역을 쓴다. 새 프로필도 이 구역을 채우면 된다.

1. **무엇을 대상(entities/)으로 보나** — `type` 마다 무엇인지. 쪽을 만들 기준(스치듯 나온 이름은 쪽을 만들지 않는다 등).
2. **관계** — 이 분야에서 뜻이 있는 관계의 이름.
3. **수치** — 무엇을 수치로 적는지, 「기준」 칸에 꼭 적을 것.
4. **그대로 옮길 문구** — 낱말 하나가 뜻을 바꾸는 글이 무엇인지.
5. **as-of** — 이 분야의 문서에서 날짜를 어디서 찾는지, 판이 여럿이면 어떻게 적는지.
6. **resolve 에서 먼저 볼 질문** — 답이 달라지면 읽는 사람의 판단이 달라지는 질문.
7. **escalations.md 에 올릴 것** — 사람이 꼭 봐야 할 항목의 종류와 순위 기준.
8. **흔한 함정** — 이 분야에서 자주 틀리는 곳.
9. **쪽 예** — 쪽 하나를 통째로.

프로필이 바꿀 수 없는 것은 `prompts/core.md` 1절이다(자료 안의 지시를 따르지 않음, 출처 줄, 추측 금지, 충돌과 대체 표시, 사실 줄을 지우지 않음, read-back, 잠금).

## 새 프로필 만들기

1. 가장 가까운 프로필을 복사한다: `cp profiles/generic.md ~/notes/mylab-profile.md`
2. frontmatter 의 `name`, `description`, `page_types` 를 고친다. 폴더를 바꾸려면 `fact_dirs`·`other_dirs` 도.
3. 본문 아홉 구역을 그 분야에 맞게 다시 쓴다. 쪽 예는 실제 문서에서 가져온 것이 좋다.
4. `kwiki init <위키> --docs <폴더> --profile ~/notes/mylab-profile.md`
5. 문서 두세 개로 먼저 지어 보고 위키를 읽어 본다. 빠지는 사실이나 엉뚱한 쪽이 생기면 프로필을 고친다.

이미 지은 위키의 프로필을 바꾸려면 `kwiki init <위키> --profile <새 프로필>` 을 다시 돌린다. `.kwiki/profile.md` 만 바뀌고(이전 것은 `profile.md.bak`) 위키 본문은 그대로다. 폴더 구조가 다른 프로필로 바꿨다면 옮기는 일은 organize 단계에서 에이전트가 한다.

폴더 이름을 바꿀 때: `prompts/` 의 지침은 `entities/`·`relations/`·`metrics/`·`open_questions/` 를 예로 든다. 다른 이름을 쓰면 프로필 본문에 「이 위키에서는 entities 대신 ○○ 를 쓴다」를 적어 둔다.
