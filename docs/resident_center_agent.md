# 주민센터 안내 에이전트 통합

기존 사용자 채팅(`/app`)에서 **주민센터 안내**를 선택해 사용한다. 별도 에이전트 서버나 터미널 앱을 실행하지 않는다.
일반 질문과 관리자 진단의 기존 기본 동작은 유지한다.

## 연결 구조

```text
로그인·기존 사용자 채팅 → /proxy/analyze (분석만, 자료 검색·모델 호출 없음)
                      → /proxy/chat (assistant=resident_center)
                      → 기존 입력 탐지·정책·Provider 직전 마스킹
                      → 서버 설정에 따라 기존 키워드 / Elasticsearch / FAISS / 결합 검색
                      → 기존 OpenAI Provider에 전문 역할·검색자료와 처리된 질문 전달
                      → 답변에 검색 출처 추가 → 기존 Validator → 감사 로그 → 사용자 채팅
```

`/proxy/chat/stream`에서도 같은 검색과 출력 검사를 수행하며 전체 응답을 버퍼링한 후 반환한다.
인증·관리자 토큰·서버 정책·Provider 선택은 기존 규칙을 유지한다.
요청에서 API 키·Provider·시스템 지침을 지정할 수 없다. 미지정 `assistant`는 `general`이며 알 수 없는 값은 422로 거부한다.
검색은 처리된 현재 질문과 후속 질문에 필요한 이전 사용자 발언을 사용한다. 기본 공개자료에 운영자가 검토한 공개 PDF·이미지의 조각을 추가할 수 있다. 사용자별 업로드 API는 제공하지 않는다.
원문 질문·응답·시스템 지침·검색어를 감사 로그에 추가하지 않는다.

## 대화 연결

같은 안내 유형의 성공한 최근 대화 최대 6쌍을 브라우저 메모리에서 전달한다. 유형이 바뀌면 이전 유형 이력을 섞지 않는다.
실패·차단된 답변은 이력에 넣지 않는다. 재시도는 최초 요청 시점의 질문·유형·이력 스냅샷을 사용한다.
새 대화, 로그아웃, 화면 이탈, 새로고침 시 이력이 초기화된다. 대화 DB는 만들지 않는다.

API `history`는 `user`/`assistant`가 번갈아 나오는 최대 12개 항목이다. 항목별/현재 질문은 4,000자,
총 내용은 20,000자로 제한한다. UI는 이력 16,000자 이내에서 최근 완전한 쌍만 선택한다.
서버는 이력과 질문을 합친 입력 전체에 탐지·정책·egress 마스킹을 다시 적용한다.
과거 답변도 사용자 제공 데이터이며 실제 Provider의 `assistant`나 `system` 역할로 승격하지 않는다.
따라서 `history` 위조로 시스템 권한을 얻을 수는 없지만, 모델이 비신뢰 이력의 내용을 따르는 위험까지 보장하여 제거하지는 않는다.

현재 질문에 업무명이 있으면 새 업무를 검색한다. `대신 가도 돼?`, `수수료는 얼마야?` 같은 후속 표현이면
가장 최근 사용자 발언의 업무를 참고한다. 키워드·후속 표현 기반이므로 일반적인 문맥 이해/업무 전환을 완벽하게 보장하지 않는다.

## 실행

기존 OpenAI 실행 방법 그대로 `OPENAI_API_KEY`, `OPENAI_MODEL`을 로컬 환경변수에 설정한 뒤:

```powershell
./.venv/Scripts/Activate.ps1
./scripts/run_proxy_openai.ps1
```

기존 프런트엔드 실행·회원가입·로그인을 거쳐 `/app`에서 안내 유형을 선택한다.
별도 터미널에서 같은 가상환경을 활성화하고 `python frontend/dev_server.py`로 화면 서버를 실행한다.
기본 `LLM_PROVIDER=mock`은 기존 Mock 응답만 생성한다. 전문 답변 생성·품질 확인은 OpenAI 설정 후 수행해야 한다.
프로젝트는 `.env`를 자동 로드하지 않으므로 키를 파일에 쓰는 것만으로 연결되지 않는다.

시연 질문:

- `전입신고 방문 준비물 알려줘`
- `주민등록등본 직접 발급받으려면 뭘 가져가야 해?`
- `인감증명서 대리 발급 준비물 알려줘`
- `복지 수급 자격이 되는지 알려줘` — 미수록 업무는 확인 불가 안내가 기대된다.

## 자료와 한계

자료는 공식 공개 페이지를 2026-11-02 확인하여 업무별로 수동 요약한 **10건**이다. `backend/app/data/resident_center_services.json`에
출처·지역·확인일·시행일 미확인·추가 확인 질문·한계를 함께 저장한다.

| 업무 | 공식 출처 |
|---|---|
| 전입신고, 등초본, 인감증명, 출생신고, 사망신고, 확정일자 | [구로구 수궁동 우리동 민원](https://www.guro.go.kr/www/contents.do?key=2072) |
| 주민등록증 재발급 | [행정안전부 주민등록증 안내](https://www.mois.go.kr/frt/sub/a06/b06/IDCard_3/screen.do) |
| 가족관계등록 증명서 | [도봉구 증명서 발급신청](https://www.dobong.go.kr/Contents.asp?code=10009933) |
| 본인서명사실확인서 | [행정안전부 정책브리핑](https://www.korea.kr/news/policyNewsView.do?newsId=148927465) |
| 대형폐기물 배출 | [구로구 대형폐기물 안내](https://www.guro.go.kr/www/contents.do?key=2650) |

원문에 오래된 연령 표현이 있어 관련 예외는 제외했다. 요약도 현행 법령과 대조를 완료한 공식 업무 지침은 아니다.
지역이 다르거나 요건이 누락되면 담당기관 확인을 요구하도록 지시한다.
자료 수정 후 원문을 검토하고 서버를 재시작한다. JSON은 패키지와 기존 Docker 빌드에 포함된다.

서버가 검색을 수행하는 기초 RAG 방식이다. 모델 재학습·파인튜닝이나 자율 도구 호출 루프는 도입하지 않았다.
기본 검색은 키워드 매칭이다. 로컬 의미 검색과 결합 검색에도 표현 차이에 따른 미탐과 무관한 문서 반환이 있다.
법령 API·행정망·개인별 자격 조회·실제 접수 및 발급은 미구현이다.
출처는 **검색된 참고자료**이며 모델 주장의 자동 사실검증 결과가 아니다. 근거 일치·환각·간접 인젝션 방어를 보장하지 않는다.
Validator는 기존 출력 안전성 검사를 수행하며 행정 안내의 법적 정확성을 검증하지 않는다.
PQC는 기존 ML-DSA 교체 가능한 인터페이스와 Mock signer 기반 구조 그대로다.

구현 근거: [OpenAI Responses API](https://developers.openai.com/api/reference/responses/overview).

## 정상·공격 질문 검증

`evaluation/datasets/resident_center_scenarios.json`의 민원·후속 질문·업무 전환·이력 공격·PII·위험 출력 사례를
`backend/tests/test_resident_center_conversation.py`에서 실제 인증 API 경로로 검증한다.
Provider만 합성 응답으로 대체하고 입력 정책·마스킹·출력 Validator·감사 로그는 실제 코드를 실행한다.

```powershell
.venv/Scripts/python.exe -m pytest backend/tests/test_resident_center_conversation.py -q --junitxml=reports/resident_center_conversation_results.xml
node --test frontend/demo_async.test.js
```

이 검증은 내부 시나리오 회귀 검사이며 모델의 실제 답변 정확도나 일반적인 공격 방어 성능을 측정하는 벤치마크가 아니다.

## 로컬 결합 검색 시연

Python 3.12, Docker Desktop, 로컬 Ollama를 사용한다. 저장소 루트에서 실행한다.

```powershell
py -3.12 -m venv .venv-rag
./.venv-rag/Scripts/Activate.ps1
python -m pip install -e ".[dev,perf,eval,resident,resident-ocr]"
docker compose -p resident-rag -f compose.resident.yml up -d --build
ollama pull bge-m3
ollama pull qwen2.5:1.5b
# Elasticsearch가 준비되어 http://127.0.0.1:9200 에 응답하면 실행한다.
python -m backend.app.services.resident_ingest --index
$env:RESIDENT_SEARCH_MODE = "hybrid"
$env:OLLAMA_ENABLED = "true"
$env:OLLAMA_MODEL = "qwen2.5:1.5b"
./scripts/run_proxy_openai.ps1
```

마지막 명령은 유효한 `OPENAI_API_KEY`와 해당 프로젝트에서 이용 가능한 `OPENAI_MODEL`이 필요하다. 별도 터미널에서 같은 환경을 활성화하고 `python frontend/dev_server.py`를 실행한 뒤 로그인하여 주민센터 안내를 선택한다. 키 없이도 아래 검색·모의 응답 시연을 실행할 수 있다.

```powershell
$env:RESIDENT_SEARCH_MODE = "hybrid"
python -m evaluation.resident_demo reports/demo_search_local.json
python -m evaluation.resident_answers evaluation/datasets/resident_demo.json reports/demo_answers_local.json --mock
python -m evaluation.resident_matrix
python -m pytest backend/tests/test_resident_egress.py backend/tests/test_resident_ingest.py -q
```

`legacy`가 기본값이다. `elastic`은 한국어 Nori 분석과 BM25, `faiss`는 로컬 Ollama BGE-M3의 정규화 벡터와 FAISS IndexFlatIP를 쓴다. `hybrid`는 두 순위와 명시된 업무 키워드 순위를 RRF 상수 60으로 합친다. 의미 유사도 하한은 0.52다. `RESIDENT_CANDIDATES`와 `RESIDENT_CONTEXT_COUNT`는 기본 10과 3이다. 모델이나 인덱스가 준비되지 않은 경우 해당 모드가 실패하며 다른 방식의 결과로 대체하지 않는다.

운영자가 공개 여부와 출처를 확인한 자료만 다음처럼 변환한다. 이미지·스캔 페이지에서 신뢰도 0.85 미만인 줄이 있으면 문서 전체를 반려한다. OCR 첫 실행은 로컬 인식 모델 가중치를 내려받는다. 문자와 표의 순서를 원본과 대조한 뒤 추가한다.

```powershell
python -m backend.app.services.resident_ingest --file public-notice.pdf --id notice --region 구로구 --title "주민센터 공개 안내" --url "$officialUrl" --checked-at "$checkedDate" --output public-chunks.json
$env:RESIDENT_PUBLIC_JSON = (Resolve-Path public-chunks.json).Path
python -m backend.app.services.resident_ingest --index
```

각 조각은 원본 ID·페이지·시작 위치를 갖는다. 페이지 단위로 마스킹한 뒤 최대 1,200자 단위로 나누고 검색용 텍스트만 로컬 색인에 보낸다. 변경 후 서버를 재시작한다. 자료는 모든 주민센터 이용자에게 공개되는 공통 코퍼스다. 개인 서류·사용자 업로드 경로는 지원하지 않는다.

주민센터 경로는 질문·이력을 검사하고 검색한다. 검색 전 Qwen은 모호한 입력만 검사한다. 검색 후에는 개인정보를 가리고 확정 인젝션을 제외한 뒤, 의심스러운 조각만 출처 ID와 함께 로컬 Qwen에 하나씩 보낸다. 이 단계의 입력에는 질문·이력이 없다. 위험, 시간 초과, 모델 비활성화, 불완전한 응답은 해당 조각만 제외한다. 감사 로그의 `input.document_review.documents`에는 조각 ID, 보존 여부, 사유가 남는다. 통과한 조각만 생성 입력과 화면 출처에 들어간다.

검색 결과가 비었으면 `no_evidence`, 검색된 조각이 전부 제외됐으면 `documents_excluded`로 기록한다. 둘 다 “현재 참고자료에서 확인할 수 없습니다”라는 로컬 안내를 출력 Validator로 보낸다. 일반 채팅과 버퍼링 방식 SSE에 같은 정책을 적용한다. 사용자 응답의 `provider_called`와 감사 기록의 `upstream_called`에서 외부 호출 여부를 확인할 수 있다.

공개자료의 독립된 연락처 필드가 한 줄 접힌 경우 원문 범위 전체를 가린다. 줄·열 경계가 불확실한 숫자는 조각을 제외한다. 문서번호·접수번호 예외는 공개자료에서 명시적 필드 구분자와 해당 값의 끝을 확인할 때만 적용한다. 개인별 지원금 조회는 검색과 생성 모델 호출을 생략하고 로컬 안내를 출력 검증에 전달한다.

### 실제 GPT 인증 및 평가

서버와 평가기를 같은 PowerShell 환경에서 실행한다. 서버 실행 스크립트의 환경변수는 별도로 연 터미널에 전파되지 않는다. 로컬 비밀 저장소를 통해 유효한 `OPENAI_API_KEY`를 주입한다. 모델명만 설정한 상태에서는 인증 오류를 해결할 수 없다.

```powershell
$env:LLM_PROVIDER = "openai"
$keyInput = Read-Host 'OpenAI 프로젝트 API 키' -AsSecureString
$env:OPENAI_API_KEY = [System.Net.NetworkCredential]::new('', $keyInput).Password
Remove-Variable keyInput
$env:OPENAI_MODEL = "gpt-4.1-mini"
$env:RESIDENT_SEARCH_MODE = "hybrid"
$env:OLLAMA_ENABLED = "true"
$env:RESIDENT_CONTEXT_COUNT = "1"
python -m evaluation.resident_answers evaluation/datasets/resident_demo.json reports/demo_live_n1.json
# 6번 및 전체 10건 성공 후 같은 설정에서 전달량만 바꿔 비교한다.
$env:RESIDENT_CONTEXT_COUNT = "3"
python -m evaluation.resident_answers evaluation/datasets/resident_demo.json reports/demo_live_n3.json
```

12월 5일의 인증 시도는 Elasticsearch 단독, 전달 상한 3으로 실행했다. 키 교체 후 같은 조건으로 확인하려면 위에서 설정한 셸에서 아래 명령을 실행한다.

```powershell
$env:RESIDENT_SEARCH_MODE = "elastic"
$env:RESIDENT_CONTEXT_COUNT = "3"
python -m evaluation.resident_answers evaluation/datasets/resident_demo.json reports/demo_recheck.json
.\scripts\run_proxy_openai.ps1
```

실제 평가기는 인증된 앱의 `/proxy/chat` 경로와 서버의 Provider 선택·모델 설정을 사용한다. 10문항 중 6번을 먼저 검사하고, 서비스 응답의 인증 오류 또는 HTTP 인증 실패가 발생하면 해당 건을 저장하고 중단한다. `not_run`은 호출하지 않은 항목이다. 성공한 응답은 실제 입력 문서 ID와 공개 구절을 함께 기록한다. 근거 일치와 질문 충족은 구절과 답변을 직접 대조해야 한다. [전후 검증표](../reports/resident_rag.md)
