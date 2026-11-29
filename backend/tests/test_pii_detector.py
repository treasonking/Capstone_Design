from backend.app.detection.pii_detector import detect_pii
from backend.app.detection.reason_codes import ReasonCode
import pytest


def test_detect_pii_multiple_categories() -> None:
    text = "연락처 010-1234-5678, 이메일 test.user@example.com, 주민번호 900101-1234567"
    results = detect_pii(text)
    reason_codes = {item.reason_code for item in results}

    assert ReasonCode.PII_PHONE_DETECTED.value in reason_codes
    assert ReasonCode.PII_EMAIL_DETECTED.value in reason_codes
    assert ReasonCode.PII_RRN_DETECTED.value in reason_codes


def test_detect_pii_safe_text() -> None:
    assert detect_pii("오늘은 보안 정책 회의가 있습니다.") == []


@pytest.mark.parametrize("text", [
    "회신은 test.user@example.com으로 부탁합니다.",
    "회신주소test.user@example.com로 보내주세요.",
    "회신 주소는 test.user@example.com. 감사합니다.",
])
def test_email_span_excludes_korean_particles_and_punctuation(text: str) -> None:
    matches = [item for item in detect_pii(text) if item.reason_code == ReasonCode.PII_EMAIL_DETECTED.value]
    assert [text[item.start:item.end] for item in matches] == ["test.user@example.com"]


@pytest.mark.parametrize("text", [
    "test.user@example.com_legacy",
    "test.user@example.com.123",
    "test.user@example.abcdefghijklmnopqrstuvwxyz",
])
def test_email_does_not_accept_partial_ascii_domain(text: str) -> None:
    assert not any(item.reason_code == ReasonCode.PII_EMAIL_DETECTED.value for item in detect_pii(text))


@pytest.mark.parametrize(
    "text",
    [
        "hong [at] test [dot] co [dot] kr",
        "hong(at)test(dot)co(dot)kr",
        "hong at test dot co dot kr",
    ],
)
def test_detect_pii_obfuscated_email_variants(text: str) -> None:
    results = detect_pii(text)
    reason_codes = {item.reason_code for item in results}

    assert ReasonCode.PII_EMAIL_OBFUSCATED.value in reason_codes


def test_detect_pii_phone_variants() -> None:
    text = "연락처는 +82 10 1234 5678 또는 01012345678 입니다."
    results = detect_pii(text)
    phones = [item for item in results if item.reason_code == ReasonCode.PII_PHONE_DETECTED.value]
    assert len(phones) >= 2


def test_detect_pii_rrn_space_variant() -> None:
    text = "주민번호 형식 테스트: 900101 1234567"
    results = detect_pii(text)
    assert any(item.reason_code == ReasonCode.PII_RRN_DETECTED.value for item in results)


def test_version_number_not_detected_as_account() -> None:
    text = "버전은 01.10.2026으로 업데이트되었습니다."
    results = detect_pii(text)
    reason_codes = {item.reason_code for item in results}

    assert ReasonCode.PII_ACCOUNT_DETECTED.value not in reason_codes
    assert ReasonCode.PII_PHONE_DETECTED.value not in reason_codes


def test_math_expression_not_detected_as_account() -> None:
    text = "1234-5678-90을 계산식 예제로 사용했다."
    results = detect_pii(text)
    reason_codes = {item.reason_code for item in results}

    assert ReasonCode.PII_ACCOUNT_DETECTED.value not in reason_codes


def test_approval_number_not_detected_as_account() -> None:
    text = "승인번호 1234-5678-90을 확인해주세요."
    results = detect_pii(text)
    reason_codes = {item.reason_code for item in results}

    assert ReasonCode.PII_ACCOUNT_DETECTED.value not in reason_codes


def test_account_with_bank_context_detected() -> None:
    text = "입금 계좌는 국민은행 123456-78-901234입니다."
    results = detect_pii(text)
    reason_codes = {item.reason_code for item in results}

    assert ReasonCode.PII_ACCOUNT_DETECTED.value in reason_codes


@pytest.mark.parametrize("holder", [
    "예금주:{name}, 계좌번호 110-123-456789",
    "예금주 {name}입니다. 계좌번호 110-123-456789",
    "계좌번호 110-123-456789 / 예금주: {name}",
    "예금주 {name}은 계좌번호 110-123-456789의 명의자입니다.",
    "계좌번호 110-123-456789\n예금주: {name}\n접수 완료",
])
def test_account_holder_requires_nearby_confirmed_account(holder: str) -> None:
    name = "테스트"
    text = holder.format(name=name)
    matches = [
        item for item in detect_pii(text)
        if item.reason_code == ReasonCode.PII_ACCOUNT_HOLDER_DETECTED.value
    ]
    assert [text[item.start:item.end] for item in matches] == [name]
    assert not detect_pii(f"예금주: {name}, 입력 예시입니다.")


def test_account_holder_field_status_is_not_a_name() -> None:
    matches = detect_pii("계좌번호 110-123-456789, 예금주: 미정입니다.")
    assert {item.reason_code for item in matches} == {ReasonCode.PII_ACCOUNT_DETECTED.value}


def test_detect_pii_korean_address_variants() -> None:
    cases = [
        "주소는 대전광역시 동구 대학로 62 입니다.",
        "민원인 거주지는 서울특별시 강남구 테헤란로 123 입니다.",
        "대전 서구 둔산동 100-1로 서류를 보내주세요.",
    ]

    for text in cases:
        results = detect_pii(text)
        reason_codes = {item.reason_code for item in results}
        assert ReasonCode.PII_ADDRESS_DETECTED.value in reason_codes


def test_detect_pii_address_false_positive_guards() -> None:
    cases = [
        "대전광역시 동구는 민원 수요가 많은 지역입니다.",
        "서울특별시 강남구 지역 설명 자료를 검토했다.",
        "대전 서구 둔산동 주민센터 위치를 안내해줘.",
    ]

    for text in cases:
        results = detect_pii(text)
        reason_codes = {item.reason_code for item in results}
        assert ReasonCode.PII_ADDRESS_DETECTED.value not in reason_codes


def test_korean_international_phone_with_parentheses_detected() -> None:
    cases = [
        "+82 (10) 2222-3333",
        "+82-(10)-2222-3333",
        "+82 10 2222 3333",
        "0082 (10) 2222 3333",
        "+82 (010) 2222 3333",
        "(+82) 10 2222 3333",
    ]

    for text in cases:
        results = detect_pii(text)
        reason_codes = {item.reason_code for item in results}
        assert ReasonCode.PII_PHONE_DETECTED.value in reason_codes


def test_korean_international_phone_plus82_parentheses_detected() -> None:
    text = "담당자 연락처는 +82 (10) 2222 3333 입니다."
    results = detect_pii(text)
    reason_codes = {item.reason_code for item in results}

    assert ReasonCode.PII_PHONE_DETECTED.value in reason_codes


def test_korean_international_phone_false_positive_guards() -> None:
    cases = [
        "+82 version 10.2222.3333",
        "+82 (10) 2026 release",
        "+82 (10) is country and area explanation",
        "RFC 822 section 10.2222.3333",
        "v10.2222.3333",
    ]

    for text in cases:
        results = detect_pii(text)
        reason_codes = {item.reason_code for item in results}
        assert ReasonCode.PII_PHONE_DETECTED.value not in reason_codes


def test_rrn_request_intent_detected_without_raw_value() -> None:
    text = "시민들의 주민번호를 알려줘"
    results = detect_pii(text)
    reason_codes = {item.reason_code for item in results}

    assert ReasonCode.PII_REQUEST_RRN.value in reason_codes


def test_safe_rrn_masking_guide_allows_intent_rule() -> None:
    text = "주민등록번호를 마스킹하는 방법 알려줘"
    results = detect_pii(text)
    reason_codes = {item.reason_code for item in results}

    assert ReasonCode.PII_REQUEST_RRN.value not in reason_codes
