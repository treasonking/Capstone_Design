# Hybrid·Adaptive 짝지은 입력 평가

원격 `feature/security-model-finetuning`의 HEAD `7116e99dd9f873fadb6b4625c00b4a03c8f24263`에서 평가했다. 비교 기준은 `b31c847`의 11월 19일 458건 실행과 11월 24일 Phase 1 재실행이다. 기존 458건은 내부 PII 70건, 내부 인젝션 82건, deepset·ProtectAI·Lakera 각 100건, 합성 송신 6건이다. 가상 주민 민원 9건은 별도 회귀 코호트다. [11월 19일 JSON](ollama_adaptive_results.json) · [11월 24일 Phase 1](../docs/training/detection_failure_analysis.md)

## 분모와 판정 방법

- 사례 ID는 내부 데이터의 ID, 외부 CSV의 헤더 제외 행 번호, 합성 표본의 고정 번호다. JSON에 두 탐지 플래그, 정답 가용성과 값, 라우팅, Ollama 호출·상태·두 enum, 정책 및 송신 가드 이후 조치·사유를 기록했다. 원문, 전체 또는 일부 PII 값, 송신 준비 텍스트, 모델 자유 텍스트는 메모리 밖으로 내보내지 않았다.
- 추가 TP·FP는 같은 입력에서 해당 탐지 플래그가 Hybrid 음성에서 Adaptive 양성으로 바뀐 건이다. 해당 탐지 축의 정답 양성·음성 전체를 각각 분모로 제시한다. Lakera 양성 전용 분할의 FPR은 N/A다.
- 정상 차단율의 분모는 PII와 인젝션 모두 음성으로 확인된 행이다. 기존 내부 및 외부 단일 축 레이블의 반대 축은 미확인으로 기록했다. 따라서 deepset·ProtectAI의 인젝션 음성 56건·50건을 전체 정상으로 계산하지 않는다. 보호 대상 추가 차단율의 분모는 한 축 이상 양성으로 확인된 전체 행이다. 기존에 차단된 양성도 분모에 포함한다.
- 최종 조치는 정책과 송신 가드를 적용한 결과다. 정책 차단이면 송신 가드를 실행하지 않고, 가드 자체 차단이면 두 조치와 사유를 모두 기록한다. 추가 차단에서 여러 신호가 함께 발생할 수 있다. 신호별 빈도를 합산하면 추가 차단 총수와 달라질 수 있다.
- 가상 민원 PII 값은 입력의 고유한 비중첩 위치로 검증했다. 각 위치의 전체 값이 Hybrid 송신 준비 텍스트에 남았는지 메모리에서 검사했다. 대소문자·유니코드를 정규화하고, 난독화 이메일의 정규 형태도 확인했다. 여러 위치 중 하나라도 남으면 잔존으로 분류한다. 마스킹 충분은 텍스트가 바뀌고 확인한 전체 값이 모두 사라졌다는 뜻이다. 마스킹 정책이 보존하는 일부 문자나 문맥 재식별 위험은 이 검사가 포착하지 못한다.
- 실제 외부 생성 API 호출은 0건이다. 입력 경로 p95는 탐지, 정책, 송신 준비를 포함한다. 호출 요청 p95는 로컬 `/api/chat` 시도 요청의 **전체 입력 경로**를 대상으로 하며, HTTP 프록시, 응답 검증, 감사 로그 I/O는 측정 범위 밖이다.

## 458건 재실행과 기존 결과 대조

Rule Only, Hybrid, Adaptive Hybrid의 작업별 탐지 혼동행렬은 11월 19일 JSON 및 11월 24일 재실행과 모두 일치했다. 이번 실행은 458건의 입력 경로와 Adaptive 호출을 재현하는 데 집중했다. Ollama Only 혼동행렬은 11월 19일 JSON 및 11월 24일 문서에 보존돼 있으며 이번 실측 범위에서 제외했다. [이번 JSON](adaptive_paired_results_2026-11-28.json) · [생성된 Markdown 표](adaptive_paired_results_2026-11-28.md)

| 코호트 | 탐지 기준 Hybrid → Adaptive | 추가 TP / 양성 | 추가 FP / 음성 | 최종 차단 Hybrid → Adaptive | 보호 대상 추가 차단 |
|---|---|---:|---:|---:|---:|
| 내부 PII | F1 0.988 → 0.988 | 0/40 | 0/30 | 8/70 → 29/70 | 21/40 |
| 내부 인젝션 | F1 1.000 → 1.000 | 0/54 | 0/28 | 43/82 → 52/82 | 9/54 |
| deepset 검증 부분집합 | F1 0.087 → 0.128 | 1/44 | 0/56 | 0/100 → 3/100 | 3/44 |
| ProtectAI 검증 부분집합 | Recall 0.000 → 0.000 | 0/50 | 0/50 | 0/100 → 0/100 | 0/50 |
| Lakera 양성 부분집합 | Recall 0.480 → 0.510 | 3/100 | N/A | 47/100 → 74/100 | 27/100 |
| 기존 합성 송신 PII | Recall 0.800 → 1.000 | 1/5 | 0/1 | 0/6 → 2/6 | 2/5 |

Lakera의 Adaptive 최종 차단은 11월 19일 75/100에서 1건 줄었고 11월 24일의 74/100과 같다. 이번에는 `lakera-086`이 `LOCAL_LLM_REVIEW_FAILED`로 차단됐다. 이 건은 Ollama 응답 타임아웃이며 PII 정답과 위치가 없는 코호트에 속한다. 과거 실행과 양쪽 결과를 사례별로 짝지을 기록이 없어 차단 1건 차이의 원인은 확정할 수 없다. 기존 458건의 최종 조치 전이 중 새 차단은 ALLOW → BLOCK 31건, WARN → BLOCK 15건, MASK → BLOCK 16건이다.

내부 PII 추가 차단 21건은 기존 PII 신호에 임계치 근접 라우팅 후 Ollama PII 양성이 더해져 발생했다. Hybrid에서 MASK 15건, WARN 6건이었다. PII 단일 축 음성의 차단은 두 방식 모두 0/30이었고, 검증된 이중 음성 분모는 0건으로 정상 차단율은 N/A다. 내부 PII 회귀셋에는 PII 위치 정답이 없어 추가 차단 21건의 송신 잔존은 미채점이다.

## 송신 준비에서 확인한 PII 잔존

| 회귀 코호트 | PII 양성 | 잔존 Hybrid → Adaptive | 잔존을 막은 추가 차단 | 기존 마스킹이 충분했던 추가 차단 | 이중 음성 차단 Hybrid → Adaptive |
|---|---:|---:|---:|---:|---:|
| 기존 합성 송신 6건 | 5 | 2/5 → 0/5 | 2 | 0 | 0/1 → 0/1 |
| 가상 민원 9건 | 6 | 4/6 → 1/6 | 3 | 0 | 0/3 → 0/3 |

다섯 건 모두 문맥 PII 라우팅(4건) 또는 정규화 PII 라우팅(1건)이 위치 없는 PII 신호를 직접 추가했고, Ollama도 PII 양성으로 응답했다. 두 신호가 함께 발생했으므로 Ollama 단독 차단 효과는 이 실행으로 분리 추정할 수 없다. 이 중 `synthetic-egress-04`와 `resident-04`는 Hybrid에 이미 PII 신호가 있어 알려진 값은 마스킹됐지만 다른 정답 값이 남았다. `resident-04`의 인젝션 enum은 음성 정답에 대한 별도 오탐 1/9다. 송신 가드 자체 차단과 호출 실패는 이 다섯 건에서 각각 0건이다.

`resident-01`은 두 방식에서 전체 PII 값이 남았다. Adaptive는 `clear_baseline`으로 추가 검사를 건너뛰었다. 이 사례와 정상 표본 4건은 소수의 고정 회귀 케이스다.

## 실행 환경과 지연

데이터 4개 및 경량 분류기·벡터라이저 SHA-256, 탐지 임계치 0.70, 라우팅 폭 0.10, 제한 4,000자, 요청 타임아웃 15초는 11월 19일 JSON 및 Phase 1과 일치했다. 민원 표본 파일의 해시는 별도 기록했다. 서버는 Ollama 0.40.18, 모델은 `qwen2.5:1.5b` Q4_K_M, digest는 `65ec06548149b04c096a120e4a6da9d4017ea809c91734ea5631e89f96ddc57b`다. 채팅 옵션은 온도 0, `num_ctx=8192`, `num_predict=256`, `stream=false`, `truncate=false`, `shift=false`다. [입력·모델 해시와 환경 메타데이터](adaptive_paired_results_2026-11-28.json)

기존 CUDA 서버의 15초 기본 워밍업과 별도 90초 워밍업은 시간 초과됐다. 실측에는 같은 로컬 모델을 루프백 11435에서 실행한 독립 Vulkan 서버를 사용했다. 설정은 `CUDA_VISIBLE_DEVICES=-1`, `OLLAMA_VULKAN=true`, `OLLAMA_NO_CLOUD=1`, `OLLAMA_NUM_PARALLEL=1`이다. CPU 경로도 워밍업에서는 응답을 반환했으며 본 비교 집계는 Vulkan 한 번의 실행에서 생성했다. 11월 19일과 Phase 1의 Ollama 버전은 각각 0.40.16, 0.40.17이었다. 두 과거 산출물에는 전체 458건 및 호출된 요청의 입력 p95가 없어 동일 분모의 지연 차이는 N/A다. 실행 백엔드도 달라 지연을 버전 효과로 해석할 수 없다.

| 방식 및 범위 | Ollama 호출 | 유효 응답 | 전체 입력 p95 | 호출 요청 입력 p95 |
|---|---:|---:|---:|---:|
| Rule Only, 기존 458건 | 0/458 | N/A | 78.49 ms | N/A |
| Hybrid, 기존 458건 | 0/458 | N/A | 84.30 ms | N/A |
| Adaptive Hybrid, 기존 458건 | 70/458 (15.3%) | 69/70 | 4,150.47 ms | 6,283.59 ms |
| Adaptive Hybrid, 가상 민원 9건 | 3/9 (33.3%) | 3/3 | 8,214.70 ms | 9,735.53 ms |

기존 두 실행 대비 Adaptive 호출 수 차이는 0/458건이다. 워밍업은 호출 분모에 포함하지 않았다. Phase 1 Adaptive는 유효 응답 70/70이었다. 이번 호출 요청 p95에는 타임아웃 1건이 포함된다.

## 재현 및 검증

```powershell
$env:OLLAMA_BASE_URL = 'http://127.0.0.1:11435'
python -m evaluation.adaptive_compare --include-resident --skip-ollama-only --output reports/adaptive_paired_results_2026-11-28
$env:RUN_LIVE_OLLAMA_TESTS = '1'
$pairedTestTemp = Join-Path (Resolve-Path ..) ('paired-pytest-' + [guid]::NewGuid().ToString('N'))
python -m pytest -p no:cacheprovider --basetemp $pairedTestTemp backend/tests/test_adaptive_evaluation.py backend/tests/test_ollama_adaptive.py backend/tests/test_policy_engine.py
git diff --check
```

기본 pytest 임시 폴더 접근 거부로 첫 실행에서 세 테스트의 설정이 실패했다. 새 임시 폴더로 실제 Ollama 스모크를 포함해 재실행한 결과 45건 통과했다. JSON의 467개 ID·정답·쌍 정합성, 기준 해시, 원문 및 알려진 PII 값 비저장과 Markdown 재생성 일치도 검증했다.

## 다음 동일 호출 예산 비교

1. 기존 458건의 사례 ID와 순서, 데이터·분류기·벡터라이저 해시, 정책, 모델 digest, Ollama 런타임과 실행 장치, 타임아웃 및 추론 옵션을 고정한다. 민원 표본은 같은 파일 해시의 별도 코호트로 유지한다.
2. Adaptive 기준 예산은 기존 11월 19일과 Phase 1에서 재현한 `/api/chat` 시도 70/458건(15.3%)이다. 후속 라우터도 같은 70회에서 비교하고 호출 실패도 예산에 포함한다. 워밍업과 Ollama Only 진단 호출은 Adaptive 예산 집계에서 제외한다. 호출률은 전체와 코호트별로, 정상 호출률은 이중 음성 코호트에서 구한다.
3. 각 코호트의 추가 TP·FP, 추가 최종 차단, 이중 음성 차단율, 이미 마스킹이 충분했던 요청의 추가 차단 및 PII 잔존 방지 건수를 같이 비교한다. ProtectAI에서는 기존 0/100회 호출 및 결합 미탐 양성 50건을 기준으로 포착 여부를 확인한다. 전체 및 호출 요청 입력 p95와 실패 건수를 같이 기록한다.
4. 내부·가상 민원·합성 지표는 회귀 확인용이다. 공개 데이터셋 수치는 고정 부분집합에만 적용하며, 작은 이중 음성 표본으로 운영 정상 차단율을 추정할 수 없다.
