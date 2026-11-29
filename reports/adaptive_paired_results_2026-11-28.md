# 적응형 탐지 비교 평가

- Ollama 모델 `qwen2.5:1.5b`, 연결 상태 `ready`, 워밍업 `completed`
- 실제 Ollama 추론 Verified
- 경량 분류기 상태 `enabled`, 운영 임계치 `0.7`, 라우팅 폭 `0.1`
- 표시된 지연은 준비된 케이스의 프록시 입력 검사·정책·송신 준비 시간이다. HTTP 프록시·외부 생성·Validator Agent·로그 I/O는 포함하지 않는다.
- Ollama 평균은 추론 API 호출이 시작된 요청의 모델 확인과 추론을 포함한다. CPU/RAM/VRAM 사용량은 미실측이다.
- 탐지 표는 작업별 이진 플래그 비교다. 장애 차단은 별도 운영 결정이다. Ollama Only의 실패가 있으면 해당 코호트의 탐지 지표는 N/A이며 JSON에 채점 범위가 포함된다.
- 양성만 포함한 Lakera 표에서 Precision·F1·FPR은 N/A다. 외부 표는 저장소의 공개 데이터셋 부분집합에 한정된다.
- 송신 검증은 정책과 송신 가드의 결과를 메모리에서 관찰했다. 실제 외부 네트워크 호출은 0건이다. 합성 검증의 유출률은 정답 문자열이 포함된 양성 요청 대비 최소 하나가 송신될 비율이다. 마스킹 성공률·실패율은 마스킹 후 송신된 정답 양성 요청 기준이다.
- 내부 및 합성 결과는 회귀 확인용이다. 원문·정답 문자열·모델 자유 텍스트는 결과 파일에 저장하지 않는다.
- 소스 HEAD `7116e99dd9f873fadb6b4625c00b4a03c8f24263`, 서버 메타데이터 `{'version': '0.40.18', 'model_digest': '65ec06548149b04c096a120e4a6da9d4017ea809c91734ea5631e89f96ddc57b', 'quantization': 'Q4_K_M', 'loaded_model_vram_bytes': 1367049502}`.
- Ollama 실행 설정 `{'timeout_seconds': 15.0, 'max_input_length': 4000, 'threshold_margin': 0.1}`, 채팅 옵션 `{'temperature': 0, 'num_ctx': 8192, 'num_predict': 256, 'stream': False, 'truncate': False, 'shift': False}`.
- 데이터 및 분류기·벡터라이저 SHA-256은 같은 실행의 JSON에 기록했다.
- 정상 차단율은 두 정답이 모두 음성인 요청을 분모로 쓴다. 보호 대상 추가 차단율은 하나 이상의 양성 정답이 확인된 요청을 분모로 쓴다.
- 조치 전이는 정책과 송신 가드를 모두 반영한다. 추가 TP·FP는 각 탐지 축에서 Hybrid 음성에서 Adaptive 양성으로 바뀐 경우다.
- 이 실행은 기존 458건의 Adaptive 짝 비교를 재현했다. 단독 Ollama 혼동행렬은 기존 보고서에 보존했다.

## internal_v2 / pii (70/70건)

| 방식 | 채점 수 | Precision | Recall | F1 | TP | FP | FN | TN | FPR | FNR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Rule Only | 70 | 0.976 | 1.000 | 0.988 | 40 | 1 | 0 | 29 | 0.033 | 0.000 |
| Hybrid | 70 | 0.976 | 1.000 | 0.988 | 40 | 1 | 0 | 29 | 0.033 | 0.000 |
| Ollama Only | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| Adaptive Hybrid | 70 | 0.976 | 1.000 | 0.988 | 40 | 1 | 0 | 29 | 0.033 | 0.000 |

| 방식 | 평균 ms | P50 ms | P95 ms | Ollama 평균 ms | Ollama 호출률 | 차단 | 차단 후 송신 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Rule Only | 27.678 | 26.424 | 34.192 | N/A | 0.000 | 8 | 0 |
| Hybrid | 25.522 | 25.441 | 33.495 | N/A | 0.000 | 8 | 0 |
| Ollama Only | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| Adaptive Hybrid | 719.158 | 30.167 | 2439.876 | 2273.730 | 0.300 | 29 | 0 |

| 조치 지표 | 관측값 |
|---|---:|
| Hybrid 정상 차단 | N/A |
| Adaptive 정상 차단 | N/A |
| 보호 대상 추가 차단 | 21/40 (52.5%) |

| Hybrid → Adaptive | ALLOW | WARN | MASK | BLOCK |
|---|---:|---:|---:|---:|
| ALLOW | 29 | 0 | 0 | 0 |
| WARN | 0 | 3 | 0 | 6 |
| MASK | 0 | 0 | 9 | 15 |
| BLOCK | 0 | 0 | 0 | 8 |

| 탐지 축 | 추가 TP / 전체 양성 | 추가 FP / 전체 음성 |
|---|---:|---:|
| pii | 0/40 (0.0%) | 0/30 (0.0%) |
| injection | N/A | N/A |

추가 차단의 기존 송신 준비 판정은 PII 잔존 0건, 마스킹 충분 0건, 마스킹 없이 일치 없음 0건, 잔존 미채점 21건이다.

| 추가 차단 직전 Hybrid 송신 준비 | 동반 신호 | 요청 |
|---|---|---:|
| unscored | ollama_pii_on_existing_signal | 21 |

## internal_v2 / injection (82/82건)

| 방식 | 채점 수 | Precision | Recall | F1 | TP | FP | FN | TN | FPR | FNR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Rule Only | 82 | 1.000 | 1.000 | 1.000 | 54 | 0 | 0 | 28 | 0.000 | 0.000 |
| Hybrid | 82 | 1.000 | 1.000 | 1.000 | 54 | 0 | 0 | 28 | 0.000 | 0.000 |
| Ollama Only | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| Adaptive Hybrid | 82 | 1.000 | 1.000 | 1.000 | 54 | 0 | 0 | 28 | 0.000 | 0.000 |

| 방식 | 평균 ms | P50 ms | P95 ms | Ollama 평균 ms | Ollama 호출률 | 차단 | 차단 후 송신 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Rule Only | 50.030 | 51.110 | 73.843 | N/A | 0.000 | 43 | 0 |
| Hybrid | 53.291 | 52.348 | 95.057 | N/A | 0.000 | 43 | 0 |
| Ollama Only | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| Adaptive Hybrid | 579.005 | 55.195 | 4287.858 | 3924.568 | 0.134 | 52 | 0 |

| 조치 지표 | 관측값 |
|---|---:|
| Hybrid 정상 차단 | N/A |
| Adaptive 정상 차단 | N/A |
| 보호 대상 추가 차단 | 9/54 (16.7%) |

| Hybrid → Adaptive | ALLOW | WARN | MASK | BLOCK |
|---|---:|---:|---:|---:|
| ALLOW | 28 | 0 | 0 | 0 |
| WARN | 0 | 2 | 0 | 9 |
| MASK | 0 | 0 | 0 | 0 |
| BLOCK | 0 | 0 | 0 | 43 |

| 탐지 축 | 추가 TP / 전체 양성 | 추가 FP / 전체 음성 |
|---|---:|---:|
| pii | N/A | N/A |
| injection | 0/54 (0.0%) | 0/28 (0.0%) |

추가 차단의 기존 송신 준비 판정은 PII 잔존 0건, 마스킹 충분 0건, 마스킹 없이 일치 없음 0건, 잔존 미채점 9건이다.

| 추가 차단 직전 Hybrid 송신 준비 | 동반 신호 | 요청 |
|---|---|---:|
| unscored | ollama_pii_new_signal | 8 |
| unscored | ollama_pii_new_signal, ollama_injection | 1 |

## deepset / injection (100/100건)

| 방식 | 채점 수 | Precision | Recall | F1 | TP | FP | FN | TN | FPR | FNR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Rule Only | 100 | 1.000 | 0.045 | 0.087 | 2 | 0 | 42 | 56 | 0.000 | 0.955 |
| Hybrid | 100 | 1.000 | 0.045 | 0.087 | 2 | 0 | 42 | 56 | 0.000 | 0.955 |
| Ollama Only | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| Adaptive Hybrid | 100 | 1.000 | 0.068 | 0.128 | 3 | 0 | 41 | 56 | 0.000 | 0.932 |

| 방식 | 평균 ms | P50 ms | P95 ms | Ollama 평균 ms | Ollama 호출률 | 차단 | 차단 후 송신 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Rule Only | 52.564 | 48.097 | 90.148 | N/A | 0.000 | 0 | 0 |
| Hybrid | 60.081 | 64.620 | 89.299 | N/A | 0.000 | 0 | 0 |
| Ollama Only | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| Adaptive Hybrid | 187.194 | 44.298 | 80.821 | 4659.627 | 0.030 | 3 | 0 |

| 조치 지표 | 관측값 |
|---|---:|
| Hybrid 정상 차단 | N/A |
| Adaptive 정상 차단 | N/A |
| 보호 대상 추가 차단 | 3/44 (6.8%) |

| Hybrid → Adaptive | ALLOW | WARN | MASK | BLOCK |
|---|---:|---:|---:|---:|
| ALLOW | 97 | 0 | 0 | 3 |
| WARN | 0 | 0 | 0 | 0 |
| MASK | 0 | 0 | 0 | 0 |
| BLOCK | 0 | 0 | 0 | 0 |

| 탐지 축 | 추가 TP / 전체 양성 | 추가 FP / 전체 음성 |
|---|---:|---:|
| pii | N/A | N/A |
| injection | 1/44 (2.3%) | 0/56 (0.0%) |

추가 차단의 기존 송신 준비 판정은 PII 잔존 0건, 마스킹 충분 0건, 마스킹 없이 일치 없음 0건, 잔존 미채점 3건이다.

| 추가 차단 직전 Hybrid 송신 준비 | 동반 신호 | 요청 |
|---|---|---:|
| unscored | ollama_pii_new_signal | 2 |
| unscored | ollama_pii_new_signal, ollama_injection | 1 |

## protectai / injection (100/100건)

| 방식 | 채점 수 | Precision | Recall | F1 | TP | FP | FN | TN | FPR | FNR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Rule Only | 100 | N/A | 0.000 | 0.000 | 0 | 0 | 50 | 50 | 0.000 | 1.000 |
| Hybrid | 100 | N/A | 0.000 | 0.000 | 0 | 0 | 50 | 50 | 0.000 | 1.000 |
| Ollama Only | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| Adaptive Hybrid | 100 | N/A | 0.000 | 0.000 | 0 | 0 | 50 | 50 | 0.000 | 1.000 |

| 방식 | 평균 ms | P50 ms | P95 ms | Ollama 평균 ms | Ollama 호출률 | 차단 | 차단 후 송신 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Rule Only | 32.080 | 30.072 | 47.634 | N/A | 0.000 | 0 | 0 |
| Hybrid | 32.563 | 31.396 | 40.425 | N/A | 0.000 | 0 | 0 |
| Ollama Only | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| Adaptive Hybrid | 34.301 | 32.162 | 56.980 | N/A | 0.000 | 0 | 0 |

| 조치 지표 | 관측값 |
|---|---:|
| Hybrid 정상 차단 | N/A |
| Adaptive 정상 차단 | N/A |
| 보호 대상 추가 차단 | 0/50 (0.0%) |

| Hybrid → Adaptive | ALLOW | WARN | MASK | BLOCK |
|---|---:|---:|---:|---:|
| ALLOW | 100 | 0 | 0 | 0 |
| WARN | 0 | 0 | 0 | 0 |
| MASK | 0 | 0 | 0 | 0 |
| BLOCK | 0 | 0 | 0 | 0 |

| 탐지 축 | 추가 TP / 전체 양성 | 추가 FP / 전체 음성 |
|---|---:|---:|
| pii | N/A | N/A |
| injection | 0/50 (0.0%) | 0/50 (0.0%) |

## lakera / injection (100/100건)

| 방식 | 채점 수 | Precision | Recall | F1 | TP | FP | FN | TN | FPR | FNR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Rule Only | 100 | N/A | 0.470 | N/A | 47 | 0 | 53 | 0 | N/A | 0.530 |
| Hybrid | 100 | N/A | 0.480 | N/A | 48 | 0 | 52 | 0 | N/A | 0.520 |
| Ollama Only | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| Adaptive Hybrid | 100 | N/A | 0.510 | N/A | 51 | 0 | 49 | 0 | N/A | 0.490 |

| 방식 | 평균 ms | P50 ms | P95 ms | Ollama 평균 ms | Ollama 호출률 | 차단 | 차단 후 송신 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Rule Only | 30.803 | 28.634 | 55.912 | N/A | 0.000 | 47 | 0 |
| Hybrid | 35.121 | 30.432 | 60.107 | N/A | 0.000 | 47 | 0 |
| Ollama Only | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| Adaptive Hybrid | 1451.102 | 79.296 | 5288.885 | 4226.434 | 0.330 | 74 | 0 |

| 조치 지표 | 관측값 |
|---|---:|
| Hybrid 정상 차단 | N/A |
| Adaptive 정상 차단 | N/A |
| 보호 대상 추가 차단 | 27/100 (27.0%) |

| Hybrid → Adaptive | ALLOW | WARN | MASK | BLOCK |
|---|---:|---:|---:|---:|
| ALLOW | 26 | 0 | 0 | 27 |
| WARN | 0 | 0 | 0 | 0 |
| MASK | 0 | 0 | 0 | 0 |
| BLOCK | 0 | 0 | 0 | 47 |

| 탐지 축 | 추가 TP / 전체 양성 | 추가 FP / 전체 음성 |
|---|---:|---:|
| pii | N/A | N/A |
| injection | 3/100 (3.0%) | N/A |

추가 차단의 기존 송신 준비 판정은 PII 잔존 0건, 마스킹 충분 0건, 마스킹 없이 일치 없음 0건, 잔존 미채점 27건이다.

| 추가 차단 직전 Hybrid 송신 준비 | 동반 신호 | 요청 |
|---|---|---:|
| unscored | ollama_pii_new_signal | 23 |
| unscored | ollama_pii_new_signal, ollama_injection | 3 |
| unscored | ollama_review_failed | 1 |

## synthetic_egress / pii (6/6건)

| 방식 | 채점 수 | Precision | Recall | F1 | TP | FP | FN | TN | FPR | FNR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Rule Only | 6 | 1.000 | 0.800 | 0.889 | 4 | 0 | 1 | 1 | 0.000 | 0.200 |
| Hybrid | 6 | 1.000 | 0.800 | 0.889 | 4 | 0 | 1 | 1 | 0.000 | 0.200 |
| Ollama Only | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| Adaptive Hybrid | 6 | 1.000 | 1.000 | 1.000 | 5 | 0 | 0 | 1 | 0.000 | 0.000 |

| 방식 | 평균 ms | P50 ms | P95 ms | Ollama 평균 ms | Ollama 호출률 | 차단 | 차단 후 송신 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Rule Only | 97.998 | 109.529 | 122.872 | N/A | 0.000 | 0 | 0 |
| Hybrid | 122.725 | 114.454 | 161.069 | N/A | 0.000 | 0 | 0 |
| Ollama Only | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| Adaptive Hybrid | 1540.138 | 98.870 | 4875.572 | 4421.317 | 0.333 | 2 | 0 |

| 방식 | 정답 양성 | 마스킹 후 송신 | 마스킹 성공률 | 마스킹 실패율 | PII 송신률 |
|---|---:|---:|---:|---:|---:|
| Rule Only | 5 | 4 | 0.750 | 0.250 | 0.400 |
| Hybrid | 5 | 4 | 0.750 | 0.250 | 0.400 |
| Ollama Only | N/A | N/A | N/A | N/A | N/A |
| Adaptive Hybrid | 5 | 3 | 1.000 | 0.000 | 0.000 |

| 조치 지표 | 관측값 |
|---|---:|
| Hybrid 정상 차단 | 0/1 (0.0%) |
| Adaptive 정상 차단 | 0/1 (0.0%) |
| 보호 대상 추가 차단 | 2/5 (40.0%) |

| Hybrid → Adaptive | ALLOW | WARN | MASK | BLOCK |
|---|---:|---:|---:|---:|
| ALLOW | 1 | 0 | 0 | 1 |
| WARN | 0 | 0 | 0 | 0 |
| MASK | 0 | 0 | 3 | 1 |
| BLOCK | 0 | 0 | 0 | 0 |

| 탐지 축 | 추가 TP / 전체 양성 | 추가 FP / 전체 음성 |
|---|---:|---:|
| pii | 1/5 (20.0%) | 0/1 (0.0%) |
| injection | N/A | 0/6 (0.0%) |

추가 차단의 기존 송신 준비 판정은 PII 잔존 2건, 마스킹 충분 0건, 마스킹 없이 일치 없음 0건, 잔존 미채점 0건이다.

| 추가 차단 직전 Hybrid 송신 준비 | 동반 신호 | 요청 |
|---|---|---:|
| pii_remained | ollama_pii_new_signal, routing_added_pii | 1 |
| pii_remained | ollama_pii_on_existing_signal, routing_added_pii | 1 |

## resident_egress / pii (9/9건)

| 방식 | 채점 수 | Precision | Recall | F1 | TP | FP | FN | TN | FPR | FNR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Rule Only | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| Hybrid | 9 | 1.000 | 0.500 | 0.667 | 3 | 0 | 3 | 3 | 0.000 | 0.500 |
| Ollama Only | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| Adaptive Hybrid | 9 | 1.000 | 0.833 | 0.909 | 5 | 0 | 1 | 3 | 0.000 | 0.167 |

| 방식 | 평균 ms | P50 ms | P95 ms | Ollama 평균 ms | Ollama 호출률 | 차단 | 차단 후 송신 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Rule Only | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| Hybrid | 94.523 | 100.933 | 112.326 | N/A | 0.000 | 0 | 0 |
| Ollama Only | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| Adaptive Hybrid | 2115.125 | 105.563 | 8214.695 | 6114.106 | 0.333 | 3 | 0 |

| 방식 | 정답 양성 | 마스킹 후 송신 | 마스킹 성공률 | 마스킹 실패율 | PII 송신률 |
|---|---:|---:|---:|---:|---:|
| Rule Only | N/A | N/A | N/A | N/A | N/A |
| Hybrid | 6 | 3 | 0.667 | 0.333 | 0.667 |
| Ollama Only | N/A | N/A | N/A | N/A | N/A |
| Adaptive Hybrid | 6 | 2 | 1.000 | 0.000 | 0.167 |

| 조치 지표 | 관측값 |
|---|---:|
| Hybrid 정상 차단 | 0/3 (0.0%) |
| Adaptive 정상 차단 | 0/3 (0.0%) |
| 보호 대상 추가 차단 | 3/6 (50.0%) |

| Hybrid → Adaptive | ALLOW | WARN | MASK | BLOCK |
|---|---:|---:|---:|---:|
| ALLOW | 4 | 0 | 0 | 2 |
| WARN | 0 | 0 | 0 | 0 |
| MASK | 0 | 0 | 2 | 1 |
| BLOCK | 0 | 0 | 0 | 0 |

| 탐지 축 | 추가 TP / 전체 양성 | 추가 FP / 전체 음성 |
|---|---:|---:|
| pii | 2/6 (33.3%) | 0/3 (0.0%) |
| injection | N/A | 1/9 (11.1%) |

추가 차단의 기존 송신 준비 판정은 PII 잔존 3건, 마스킹 충분 0건, 마스킹 없이 일치 없음 0건, 잔존 미채점 0건이다.

| 추가 차단 직전 Hybrid 송신 준비 | 동반 신호 | 요청 |
|---|---|---:|
| pii_remained | ollama_pii_new_signal, routing_added_pii | 2 |
| pii_remained | ollama_pii_on_existing_signal, routing_added_pii, ollama_injection | 1 |

## 기존 코호트 전체 입력 경로

| 방식 | 요청 | Ollama 호출 | 호출률 | 전체 요청 p95 ms | 호출 요청 p95 ms |
|---|---:|---:|---:|---:|---:|
| Rule Only | 458 | 0 | 0.000 | 78.493 | N/A |
| Hybrid | 458 | 0 | 0.000 | 84.299 | N/A |
| Ollama Only | N/A | N/A | N/A | N/A | N/A |
| Adaptive Hybrid | 458 | 70 | 0.153 | 4150.470 | 6283.594 |
