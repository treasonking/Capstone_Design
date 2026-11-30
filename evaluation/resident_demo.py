"""Benchmark the actual synchronous retrieval entry point after warm-up."""
import argparse
import json
import statistics
import time
from pathlib import Path

from backend.app.services.resident_center_agent import search_services
from backend.app.detection.pii_detector import detect_pii
from backend.app.engine.masking import apply_masking

def measure():
    cases = json.loads(Path("evaluation/datasets/resident_demo.json").read_text(encoding="utf-8-sig"))
    for case in cases:
        query = apply_masking(case["question"], detect_pii(case["question"]))
        search_services(query)
        times = []
        for _ in range(5):
            start = time.perf_counter_ns()
            docs = search_services(query)
            times.append((time.perf_counter_ns() - start) / 1e6)
        case.update(ids=[doc["id"] for doc in docs], median_ms=round(statistics.median(times), 4))
    return cases

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_text(json.dumps(measure(), ensure_ascii=False, indent=2), encoding="utf8")
