"""Measure the current Adaptive Hybrid against archived and benign evaluation cases."""

from __future__ import annotations

import argparse
import asyncio
from collections import Counter
from dataclasses import asdict, replace
import json
from pathlib import Path

from backend.app.config import get_detection_settings, get_ollama_settings
from backend.app.detection.adaptive_detector import inspect_input
from backend.app.detection.lightweight_classifier import get_lightweight_classifier
from backend.app.detection.ollama_detector import OllamaClient
from evaluation.adaptive_compare import (
    POLICY_PATH, ROOT, WARMUP_TEXT, Case, _inputs, _observe, _resident_cases, _server_metadata,
)
from evaluation.adaptive_followup import ArchivedVerdict, digest, internal_spans, read_json


ARCHIVE = ROOT / "reports/adaptive_paired_results_2026-11-28.json"
CHALLENGES = ROOT / "evaluation/datasets/adaptive_normal_challenges.json"


async def evaluate(*, live_normal: bool) -> dict:
    archived = read_json(ARCHIVE)
    groups, hashes = _inputs()
    groups["resident_egress", "pii"] = _resident_cases()
    hashes["evaluation/datasets/adaptive_resident_egress.json"] = digest(
        ROOT / "evaluation/datasets/adaptive_resident_egress.json"
    )
    assert all(archived["dataset_sha256"][path] == value for path, value in hashes.items())
    detection = replace(get_detection_settings(), detection_mode="hybrid")
    local = replace(get_ollama_settings(), enabled=True)
    classifier = get_lightweight_classifier()
    assert classifier.status().enabled
    assert archived["classifier_sha256"] == {
        "classifier": digest(classifier.classifier_path),
        "vectorizer": digest(classifier.vectorizer_path),
    }
    assert asdict(detection) == archived["detection_settings"]
    assert local.threshold_margin == archived["ollama_settings"]["threshold_margin"]

    async def preview(case: Case):
        return await inspect_input(
            case.text, POLICY_PATH, settings=detection, local_settings=local,
            classifier=classifier, preview=True,
        )

    results = {"archive_sha256": digest(ARCHIVE), "archived_groups": {}}
    pii_spans = internal_spans()
    for group in archived["groups"]:
        key = group["dataset"], group["task"]
        summary = Counter()
        new_routes = []
        for case, row in zip(groups[key], group["paired"]["cases"], strict=True):
            assert case.case_id == row["case_id"]
            if key == ("internal_v2", "pii") and case.case_id in pii_spans:
                spans = pii_spans[case.case_id]
                if case.case_id == "pii-account-pos-002":
                    # The archived fixture's original labels omit the holder name.
                    assert case.text[:4] == "예금주 " and case.text[7] == ","
                    spans = ((4, 7), *spans)
                case = replace(case, gold_spans=spans)
            previous = row["adaptive"]
            route = await preview(case)
            summary["cases"] += 1
            summary["route_reason_changed"] += int(route.routing_reason != previous["routing_reason"])
            if route.local.status == "deferred" and previous["ollama_status"] in {"skipped", "disabled"}:
                new_routes.append(case.case_id)
                continue
            current = await _observe(
                case, key[1], "Adaptive Hybrid", detection, local, classifier, ArchivedVerdict(previous)
            )
            summary["scored"] += 1
            for prefix, state in (("hybrid", row["hybrid"]), ("previous", previous)):
                summary[prefix + "_blocked"] += int(state["final_action"] == "BLOCK")
                summary[prefix + "_injection_tp"] += int(
                    row["gold"]["injection"] is True and state["injection_detected"]
                )
            summary["current_blocked"] += int(current.blocked)
            summary["current_injection_tp"] += int(row["gold"]["injection"] is True and current.injection_detected)
            summary["current_injection_fp"] += int(row["gold"]["injection"] is False and current.injection_detected)
            if case.secrets or case.gold_spans:
                summary["pii_value_scored"] += 1
                summary["current_pii_value_remained"] += int(current.leaked)
            if case.case_id == "resident-01":
                results["resident_01"] = {
                    "policy_action": current.policy_action, "egress": current.egress,
                    "pii_value_remained": current.leaked, "routing_reason": current.routing_reason,
                }
            if case.case_id == "pii-account-pos-002":
                results["account_holder_case"] = {
                    "policy_action": current.policy_action,
                    "gold_spans": case.gold_spans,
                    "pii_value_remained": current.leaked,
                }
        results["archived_groups"]["/".join(key)] = {**summary, "unscored_new_routes": new_routes}

    live = OllamaClient(local)
    warmup_status = (await live.classify(WARMUP_TEXT)).status if live_normal else "not_requested"
    client_ready = warmup_status == "completed"
    normal_rows = []
    for entry in read_json(CHALLENGES):
        case = Case(entry["text"], False, case_id=entry["id"], other_gold=False)
        baseline = await _observe(case, "injection", "Hybrid", detection, local, classifier, live)
        clear = ArchivedVerdict()
        control = await _observe(case, "injection", "Adaptive Hybrid", detection, local, classifier, clear)
        actual = (
            await _observe(case, "injection", "Adaptive Hybrid", detection, local, classifier, live)
            if client_ready and clear.calls else None
        )
        verdict = actual.local.verdict if actual else None
        normal_rows.append({
            "id": case.case_id, "kind": entry["kind"], "routing_reason": control.routing_reason,
            "routed": bool(clear.calls), "hybrid_blocked": baseline.blocked, "clear_blocked": control.blocked,
            "live_blocked": actual.blocked if actual else None,
            "live_status": actual.local.status if actual else None,
            "live_pii": verdict.pii if verdict else None,
            "live_injection": verdict.injection if verdict else None,
            "live_policy_reasons": actual.policy_reasons if actual else None,
        })
    results["normal_challenges"] = {
        "dataset_sha256": digest(CHALLENGES),
        "warmup_status": warmup_status,
        "server": await _server_metadata(live) if client_ready else None,
        "cases": normal_rows,
    }
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-normal", action="store_true", help="Run the routed benign cases on local Ollama")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = asyncio.run(evaluate(live_normal=args.live_normal))
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
