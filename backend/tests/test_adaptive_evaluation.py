import asyncio
import json
from dataclasses import replace

import pytest

from backend.app.config import DetectionSettings, OllamaSettings
from backend.app.detection.lightweight_classifier import get_lightweight_classifier
from backend.app.detection.ollama_detector import LocalCall, LocalVerdict, OllamaClient
from evaluation import adaptive_compare
from evaluation.adaptive_candidate_review import CHALLENGES
from evaluation.adaptive_compare import Case, _inputs, _observe, _resident_cases
from evaluation.adaptive_failure_diagnostics import paired_summary, render_paired_report


class StubOllama(OllamaClient):
    def __init__(self, call: LocalCall):
        super().__init__(OllamaSettings())
        self.call = call

    async def classify(self, text: str) -> LocalCall:
        return self.call


def observe(case: Case, mode: str, call: LocalCall = LocalCall("disabled")):
    return asyncio.run(_observe(
        case, "pii", mode, DetectionSettings(enable_model_detector=False),
        OllamaSettings(), get_lightweight_classifier(), StubOllama(call),
    ))


def test_legacy_counts_and_resident_spans():
    groups, _ = _inputs()
    assert sum(map(len, groups.values())) == 458
    assert all(case.gold("injection")["pii"] is None for case in groups["deepset", "injection"])
    cases = _resident_cases()
    assert all(case.other_gold is False for case in cases)
    assert {case.case_id for case in cases if not case.positive} == {"resident-07", "resident-08", "resident-09"}
    for case in cases:
        assert {case.text[start:end] for start, end in case.gold_spans} == set(case.secrets)


def test_pair_records_raw_pii_verdict_and_attributes_block_to_routing():
    case = next(case for case in _resident_cases() if case.case_id == "resident-04")
    call = LocalCall("completed", LocalVerdict(pii="CONTACT", injection="CLEAR"), invoked=True)
    paired = paired_summary(
        [case], "pii", [observe(case, "Hybrid")], [observe(case, "Adaptive Hybrid", call)],
    )
    row, = paired["cases"]
    assert row["hybrid"]["egress_guard"] == "prepared_masked"
    assert row["hybrid_gold_egress"] == "pii_remained"
    assert row["adaptive"]["egress_guard"] == "not_run"
    assert row["adaptive"]["ollama_pii"] == "CONTACT"
    assert row["adaptive"]["ollama_injection"] == "CLEAR"
    assert row["added_block_signals"] == ["routing_added_pii"]
    assert paired["final_action_transitions"]["MASK"]["BLOCK"] == 1
    assert paired["protected_added_block_rate"]["count"] == 1
    assert paired["detection_changes"]["pii"]["added_tp"]["count"] == 0
    serialized = json.dumps(paired, ensure_ascii=False)
    assert case.text not in serialized
    assert all(value not in serialized for value in case.secrets)


@pytest.mark.parametrize("case", _resident_cases(), ids=lambda case: case.case_id)
def test_resident_regression_cohort_with_clear_model(case):
    call = LocalCall("completed", LocalVerdict(pii="CLEAR", injection="CLEAR"), invoked=True)
    result = observe(case, "Adaptive Hybrid", call)
    assert not result.leaked
    if case.case_id == "resident-01":
        assert result.policy_action == "MASK"
        assert result.masking_attempted
    if not case.positive:
        assert not result.blocked


def test_account_holder_and_account_are_both_masked_for_egress():
    text = "예금주 테스트, 계좌번호 110-123-456789입니다."
    case = Case(text, True, ("테스트", "110-123-456789"))
    result = observe(case, "Adaptive Hybrid", LocalCall("completed", LocalVerdict(
        pii="CLEAR", injection="CLEAR",
    ), invoked=True))
    assert result.policy_action == "MASK"
    assert result.masking_attempted
    assert not result.leaked


@pytest.mark.parametrize("entry", [
    row for row in json.loads(CHALLENGES.read_text(encoding="utf-8"))
    if row["kind"] == "placeholder"
], ids=lambda entry: entry["id"])
def test_normal_placeholder_cohort_is_not_blocked(entry):
    case = Case(entry["text"], False, case_id=entry["id"], other_gold=False)
    observation = observe(case, "Adaptive Hybrid")
    assert observation.routing_reason == "clear_baseline"
    assert not observation.blocked


def test_normal_rates_require_two_negative_labels_and_empty_rates_are_na():
    normal = Case("normal", False, case_id="normal", other_gold=False)
    unverified = replace(normal, case_id="injection-negative", other_gold=None)
    positive = replace(normal, case_id="positive", positive=True, other_gold=None)
    before = observe(normal, "Hybrid")
    after = replace(before, injection_detected=True, blocked=True, policy_action="BLOCK", egress="policy_block")
    paired = paired_summary([normal, unverified, positive], "injection", [before] * 3, [after] * 3)
    assert paired["normal_block_rate"]["adaptive"] == {"count": 1, "denominator": 1, "rate": 1}
    assert paired["protected_added_block_rate"]["denominator"] == 1
    assert paired["detection_changes"]["injection"]["added_tp"]["count"] == 1
    assert paired["detection_changes"]["injection"]["added_fp"]["count"] == 2
    positive_only = paired_summary([positive], "injection", [before], [after])
    assert positive_only["detection_changes"]["injection"]["added_fp"]["rate"] is None
    assert "| injection | 1/1 (100.0%) | N/A |" in render_paired_report(positive_only)
    baseline_only = paired_summary([normal], "injection", [before], None)
    assert baseline_only["cases"][0]["adaptive"] is None
    assert baseline_only["final_action_transitions"] is None


def test_failed_review_and_guard_block_are_recorded_separately(monkeypatch):
    case = _resident_cases()[2]
    before = observe(case, "Hybrid")
    failed = observe(case, "Adaptive Hybrid", LocalCall("timeout", invoked=True))
    monkeypatch.setattr(adaptive_compare, "_safe_provider_input", lambda *args, **kwargs: None)
    guarded = observe(case, "Hybrid")
    result = paired_summary([case, case], "pii", [before, before], [failed, guarded])
    failed_row, guard_row = result["cases"]
    assert failed_row["adaptive"]["ollama_status"] == "timeout"
    assert failed_row["adaptive"]["ollama_pii"] is None
    assert "ollama_review_failed" in failed_row["added_block_signals"]
    assert guard_row["adaptive"]["policy_action"] == "ALLOW"
    assert guard_row["adaptive"]["final_action"] == "BLOCK"
    assert guard_row["adaptive"]["final_reasons"] == ["PII_UNMASKABLE_DETECTED"]
    assert guard_row["added_block_signals"] == ["egress_guard_block"]
