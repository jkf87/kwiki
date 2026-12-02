---
title: Knowledge wiki quickstart
type: concept
updated: 2026-12-02
description: 문서를 출처가 붙은 위키로 한 번 읽어 만든 뒤 위키로 답하게 하는 Managed Agents 예제 프로젝트
aliases: ["knowledge-wiki quickstart", "Knowledge wiki with a dynamic workflow"]
---
## 개요
- 말뭉치를 한 번 읽어 Managed Agents 메모리 저장소의 마크다운 지식 위키로 만든 뒤 위키로 답함. 모든 사실에 출처가 붙고, 문서 간 충돌과 대체된 수치는 그대로 남음. [quickstart_readme.md | n.d.]
- 빌드는 Managed Agents 세션 하나가 돌리는 동적 워크플로 하나이며 메시지 하나로 설명됨. [quickstart_readme.md | n.d.]
- 단계: 문서 배치마다 extractor → resolver 가 extractor 가 표시한 빈 곳을 처리 → analyzer 가 문서와 대조 → organizer 가 위키 정리. 질문은 위키를 읽기 전용으로 마운트한 세션에서 답함. [quickstart_readme.md | n.d.]
- 예제 말뭉치는 실제 완료된 비상장화(take-private) 거래의 EDGAR 공시이며 공시 자체는 포함되지 않음. 합성 파일 둘(애널리스트 노트, 공급사 CSV)이 내부 문서를 대신함. [quickstart_readme.md | n.d.]
- 합성 노트 하나는 회사 보고치와 다른 기준의 EBITDA 추정을 담아 위키가 둘을 따로 두는지 보게 함. [quickstart_readme.md | n.d.]

## 효과 주장(문서 주장)
- 위키가 있으면 작은 모델이 위키 없이 원문을 검색하는 더 큰 모델의 1점 이내 정답률을 내며, 답 하나의 가격은 약 1/15. 위키 없이 스스로 검색할 때보다 약 3점 좋음. [quickstart_readme.md | n.d.]
- 벤치마크 평균 기준 위키 구축 비용 약 $19(노트북에 기록된 실행은 약 $16). 위 큰 모델 대비 약 240개 질문이면 본전. [quickstart_readme.md | n.d.]

## 구성 파일
- distill_documents_into_knowledge_wiki.ipynb(노트북), prompts/, utilities.py, build_manifest.py, fetch_data_room.py, fetch_real_deck.py, make_analyst_docx.py, example_data/, requirements.txt. [quickstart_readme.md | n.d.]

## 실행 조건
- Managed Agents(베타) 필요. API 조직에는 기본 활성화됨. 권한 오류가 나면 조직 관리자에게 문의. [quickstart_readme.md | n.d.]
- 파이썬 3.11 이상, 공개 anthropic SDK 2.0 이상(>=2.0.0,<3). [quickstart_readme.md | n.d.] [quickstart_skill.md | n.d. | 출처 사라짐 2026-12-02]
- 인증은 표준 자격 증명 순서: ANTHROPIC_API_KEY → ANTHROPIC_AUTH_TOKEN → ANTHROPIC_PROFILE 이 가리키는 프로필 → Workload Identity Federation → 활성 ant auth login 프로필. 키와 프로필을 함께 설정하지 말 것. 오래된 키가 프로필을 가림. [quickstart_skill.md | n.d. | 출처 사라짐 2026-12-02]
- 환경변수 EDGAR_USER_AGENT 필요(SEC 정책). 없으면 자리표시 연락처를 보내 SEC 가 제한할 수 있음. [quickstart_readme.md | n.d.] [quickstart_skill.md | n.d. | 출처 사라짐 2026-12-02]
- 실행 기록은 시스템 임시 폴더(리눅스 /tmp/knowledge_wiki-<uid>/runs/)에 저장되고 COOKBOOK_RECORDS_DIR 로 바꿈. 문서 내용이 들어 있어 저장소에 넣지 않음. [quickstart_readme.md | n.d.] [quickstart_skill.md | n.d. | 출처 사라짐 2026-12-02]

## 티어와 비용
- core(기본): 공시 8건, 텍스트 2.8 MB. 기록된 실행은 23분, 목록가 약 $16. 데모 질문과 비교 측정이 이 티어용. [quickstart_readme.md | n.d.] [quickstart_skill.md | n.d. | 출처 사라짐 2026-12-02]
- quickstart: 짧은 거래 시기 공시 8건. mini: 26건(core 보다 텍스트 적음). standard: 37건. full: 거래 시기 공시 42건 전부이며 core 의 FY2022 연차보고서는 빠짐. [quickstart_readme.md | n.d.] [quickstart_skill.md | n.d. | 출처 사라짐 2026-12-02]
- core 만 기록됨. 다른 티어나 자기 폴더는 노트북이 빌드 전에 목록가 추정을 출력하고 BUDGET_USD 를 넘으면 멈춤. 빌드 세션에도 같은 예산 상한이 걸림. [quickstart_readme.md | n.d.] [quickstart_skill.md | n.d. | 출처 사라짐 2026-12-02]
- 모델 기본값: 읽는 에이전트는 claude-haiku-5-5, 리드 에이전트와 원문 기준선은 claude-sonnet-5-5. COOKBOOK_MODEL 이 전 단계를, COOKBOOK_BUILD_MODEL, COOKBOOK_CONSOLIDATE_MODEL, COOKBOOK_QUERY_MODEL, COOKBOOK_LEAD_MODEL, COOKBOOK_BASELINE_MODEL 이 단계별로 바꿈. extractor 와 analyzer 가 비용 대부분. [quickstart_readme.md | n.d.] [quickstart_skill.md | n.d. | 출처 사라짐 2026-12-02]
- 다른 티어를 받기 전 data_room/docs 를 비울 것. 받기 스크립트는 다른 티어 파일이 있으면 멈춤. [quickstart_readme.md | n.d.] [quickstart_skill.md | n.d. | 출처 사라짐 2026-12-02]

## 한계
- 위키 저장소의 파일 하나는 100 KB 까지. 큰 말뭉치에서는 주 회사 개체 쪽과 escalations.md 가 먼저 넘어 링크된 파일로 나눠야 함. [quickstart_readme.md | n.d.]
- 공유 쪽에는 에이전트가 직접 써서 서로 덮어쓰는 일이 있음. 가장 붐비는 개체 쪽에 올린 줄의 약 5% 가 내용을 잃음. 문서는 이를 감수한다고 함. [quickstart_readme.md | n.d.]
- 거래 상대가 준 오피스 파일은 믿지 못할 입력이므로 컨테이너나 노출돼도 되는 기계에서 변환하거나 믿는 도구로 먼저 텍스트로 바꿀 것. [quickstart_readme.md | n.d.]

## 실행 절차(quickstart_skill.md)
- 순서: 접근 확인 → 의존성 설치 → 인증·환경 → 티어 선택과 비용 안내 → 말뭉치 받기 → 노트북 열기. 단계마다 출력 확인 후 다음으로 감. [quickstart_skill.md | n.d. | 출처 사라짐 2026-12-02]
- 말뭉치 받기: fetch_data_room.py --tier=core, 선택으로 fetch_real_deck.py(슬라이드 6장 약 1 MB), make_analyst_docx.py. 매니페스트 다섯 개는 폴더에 포함됨. build_manifest.py 는 선택적 갱신이며 quickstart, mini, standard, full 만 다시 쓰고 core 는 건드리지 않음. 받기 전에 돌릴 것. [quickstart_readme.md | n.d.] [quickstart_skill.md | n.d. | 출처 사라짐 2026-12-02]
- 받은 뒤 data_room/docs 에 티어의 문서마다 .txt 하나. core 와 quickstart 는 8개, mini 는 26개. 노트북 정규화 단계가 합성 파일 둘(과 받았다면 슬라이드 문서)을 더함. [quickstart_skill.md | n.d. | 출처 사라짐 2026-12-02]
- 빌드는 긴 셀 하나. 중단되면 finally 가 워크플로 중지를 요청하고 기록을 저장한 뒤 세션을 보관함. 보관됐다는 출력이 없으면 직접 보관할 것. 열린 실행은 예산까지 비용이 계속 듦. [quickstart_skill.md | n.d. | 출처 사라짐 2026-12-02]
- 리드 에이전트가 워크플로를 쓰며, 실행 뒤 노트북이 그 재출력을 플랫폼 기록과 대조함. 둘이 다르면 기록이 우선. [quickstart_skill.md | n.d. | 출처 사라짐 2026-12-02]
