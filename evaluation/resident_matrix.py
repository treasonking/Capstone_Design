"""Measure search mode, candidate pool size, and generator context size."""
import csv
import json
import os
from pathlib import Path
from time import perf_counter

from backend.app.services.resident_center_agent import search_services
from backend.app.services.resident_retrieval import redact

if __name__ == "__main__":
    cases = json.loads(Path("evaluation/datasets/resident_demo.json").read_text(encoding="utf8"))
    with Path("reports/resident_matrix.csv").open("w", newline="", encoding="utf8") as out:
        writer = csv.writer(out)
        writer.writerow(["mode", "k", "n", "question", "ids", "expected", "search_ms"])
        for mode in ("elastic", "faiss", "hybrid"):
            os.environ["RESIDENT_SEARCH_MODE"] = mode
            for k in (5, 10, 20):
                for n in (1, 3, 5):
                    os.environ.update(RESIDENT_CANDIDATES=str(k), RESIDENT_CONTEXT_COUNT=str(n))
                    for i, case in enumerate(cases, 1):
                        query = redact(case["question"])
                        start = perf_counter()
                        docs = search_services(query)
                        elapsed = (perf_counter() - start) * 1000
                        writer.writerow([mode, k, n, i, "|".join(d["id"] for d in docs),
                                         case["expected"], round(elapsed, 3)])
