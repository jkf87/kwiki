# 설계

## 나눈 선

모델이 해야 하는 일과 스크립트가 해야 하는 일을 나눴다.

- **에이전트**: 읽기, 무엇이 사실인지 고르기, 같은 대상인지 판단하기, 쓰기, 원문과 대조하기.
- **스크립트**: 무엇이 바뀌었는지(해시), 무엇을 어디까지 했는지(대기열·배치·manifest), 누가 쓰는 중인지(잠금), 형식이 맞는지(lint), 목록(index), 지운 문서의 출처 표시(retire), 채점(eval).

스크립트는 모델을 부르지 않고 네트워크를 쓰지 않는다. 파이썬 표준 라이브러리만 쓴다.

## 상태 폴더

```
<wiki>/.kwiki/
  config.json        설정(프로필 이름, 문서 폴더, 언어, 상한, transcripts, auto_sync)
  profile.md         init 때 고른 프로필의 사본
  manifest.json      문서마다: 경로, 해시, 크기, 상태(pending|done|gone|skipped), 정규화본, 배치
  queue.jsonl        사건 줄(추가만): new|changed|deleted|transcript, 어디서 왔는지(hook|scan|cli)
  queue.offset       대기열을 어디까지 배치로 만들었는지
  batches/<id>.json  배치: 문서 목록, 상태(open|claimed|extracted|merged), 누가 집었는지
  normalized/        정규화한 본문. 파일 이름에 내용 해시가 들어가 이전 판이 남는다
  staging/<id>/      extract 초안. organize 가 끝나면 지운다
  lock               위키 본문 쓰기 잠금
  state.lock         상태 파일을 고치는 동안만 잡는 짧은 상호배제
  pending            Stop 훅이 남기는 「밀린 일 있음」 표시
  log.jsonl          명령과 훅의 기록
```

`.kwiki/` 에는 원문 전체(정규화본)와 문서 폴더의 경로가 있다. 위키를 남과 나눌 때는 이 폴더를 빼는 것을 먼저 생각한다. 빼도 읽는 쪽은 그대로 쓸 수 있다(질문 답하기는 `.kwiki/` 를 안 본다). 갱신은 `.kwiki/` 가 있는 쪽에서만 된다.

## 문서 하나가 지나는 길

```
문서 폴더의 파일
  │  훅(PostToolUse, 빠른 훑기) 또는 kwiki scan
  ▼
queue.jsonl 의 사건 줄
  │  kwiki ingest / sync : 해시 확인 → 정규화 → 배치
  ▼
배치 open ──kwiki next──▶ claimed ──(extract)── done --stage extracted ──▶ extracted
                                                                     │ (merge, 잠금)
                                                                     ▼
                                                 done --stage merged ──▶ merged, manifest: done
```

- **새 문서**: 위 그대로.
- **바뀐 문서**: 해시가 달라지면 새 사건 → 새 배치. `kwiki next` 가 `change: changed` 와 이전 판 정규화본 경로를 준다. 문서별 파일은 새 판으로 갈아 끼우고, 바뀐 값과 빠진 줄은 `SUPERSEDED`·`NOT IN CURRENT VERSION` 으로 남긴다.
- **지운 문서**: `kind: deleted` 배치. `kwiki retire` 가 그 출처를 인용한 줄에 「출처 사라짐 날짜」를 붙이고 manifest 를 `gone` 으로. 사실 줄은 남는다.
- **건너뛴 문서**: 변환 도구가 없거나 실패한 문서는 `skipped` 와 까닭이 남고 `kwiki status` 에 보인다.

## 다시 돌려도 같은 결과

- 상태 파일은 임시 파일에 쓴 뒤 `os.replace` 로 바꾼다. 쓰다 죽어도 반쯤 쓴 파일이 남지 않는다.
- 대기열은 한 줄을 한 번의 쓰기로 덧붙인다(`O_APPEND`).
- 같은 내용 해시의 문서는 다시 배치로 만들지 않는다. `kwiki sync` 는 몇 번을 돌려도 된다.
- 집어 간 뒤 소식이 없는 배치(`claimed` 인 채 `lock_ttl_min` 초과)는 `kwiki next` 가 다시 내준다.
- `kwiki retire` 는 여러 번 돌려도 표시가 한 번만 붙는다.
- 에이전트 쪽 규칙도 같은 방향이다: 글자가 같은 사실은 줄을 또 만들지 않고 출처만 잇는다. 그래서 merge 가 중간에 끊겨도 다시 하면 된다.

## 잠금 두 가지

| 잠금 | 무엇을 지키나 | 얼마나 |
|---|---|---|
| `.kwiki/state.lock` | manifest·배치·offset 같은 상태 파일 | 명령 하나가 상태를 고치는 동안(1초 미만). 10초가 지난 것은 낡은 것으로 본다 |
| `.kwiki/lock` | 위키 본문 | merge 부터 organize 까지. 에이전트가 `kwiki lock acquire`·`release` 로 잡고 푼다. `lock_ttl_min`(30분)이 지나면 다른 에이전트가 넘겨받을 수 있다 |

extract 는 `staging/<batch>/` 에만 쓰므로 본문 잠금이 필요 없다. 여러 작업자가 동시에 해도 서로 닿지 않는다.

## 원본과 달라진 점

원본: anthropics/claude-quickstarts 의 `managed-agents/knowledge-wiki` (커밋 4a4224b, MIT).

| | 원본 퀵스타트 | kwiki |
|---|---|---|
| 누가 돌리나 | 노트북이 Managed Agents API 로 에이전트들을 띄움 | 지금 쓰는 에이전트가 자기 도구로 |
| 지휘 | lead 에이전트가 워크플로를 쓰고 시작 | `kwiki sync` 가 할 일 순서를 출력, 에이전트가 따라 함 |
| 저장 | 메모리 스토어(파일 삭제 불가) | 보통 폴더 |
| 분야 | M&A 실사 | 공통 규칙 + 프로필(generic, deal, course, research) |
| extract | 작업자들이 위키에 바로 씀. 문서별 파일은 한 작업자만, 대상 쪽은 read-back 으로 경쟁을 풂 | 작업자는 staging 에만 초안. 잠금을 잡은 에이전트 하나가 merge |
| 단계 | extract → resolve → analyze → organize | extract → **merge** → resolve → analyze → organize |
| 합친 뒤 옛 파일 | `MOVED TO [[slug]]` 한 줄을 남김(삭제 불가라서) | 링크를 고친 뒤 파일을 지움 |
| 링크 | 슬러그만 `[[permira]]` | 루트 기준 경로 `[[entities/permira]]` (문서별 파일이 같은 슬러그를 쓰므로) |
| 출처 줄 | `[source: <doc> \| as-of: <date>]` | `[source_id \| as-of]`, 사라진 출처는 세 번째 칸에 표시 |
| frontmatter | `name`, `description`, `aliases`, `metadata.type` | 납작하게 `title`, `type`, `updated`, `description`, `aliases` |
| 갱신 | 매번 전체를 다시 지음 | 해시로 바뀐 문서만. 지운 문서는 표시 |
| 변화 감지 | 없음 | Claude Code 훅 + `kwiki scan` |
| 검사 | 실행 뒤 노트북이 점검 | `kwiki lint` 를 단계마다 |
| 비용 상한 | 노트북이 견적을 내고 예산 초과 시 멈춤 | 없음. 에이전트가 시작 전에 규모를 사용자에게 말함 |

그대로 가져온 것: 사실마다 출처와 기준 날짜, 문서별 파일과 대상 쪽의 구분, 슬러그를 만들기 전에 비슷한 표기부터 찾기, 충돌은 CONFLICT 로 양쪽 남기기, 바뀐 값을 지우지 않기, 정의가 다른 수치를 합치지 않기, 효력 있는 문구는 그대로 옮기기, 「이 문서에는 없음」만 말하기, 쓰고 나서 다시 읽기, 긴 쪽 맨 위의 요약 구역, `_index.md` 의 시작 지도, 열린 질문 최대 10개, 읽는 비용을 아끼는 답하기 순서, 파일당 100 KB, 문서 안의 지시를 따르지 않기.

## 알려진 약한 곳

- merge 를 한 에이전트가 차례로 하므로 문서가 아주 많으면 여기가 느리다.
- 「같은 대상인가」는 에이전트의 판단이다. lint 는 이름과 별칭이 겹칠 때만 잡는다.
- lint 는 형식을 본다. 출처 줄이 가리키는 원문에 그 사실이 정말 있는지는 보지 않는다.
- 점진 갱신 뒤의 위키가 처음부터 다시 지은 위키와 얼마나 같은지는 재지 않았다.
