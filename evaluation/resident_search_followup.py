"""Trace actual pre-cutoff ranks and compare independent resident questions."""
import json
import os
import sys
from pathlib import Path

import faiss
from backend.app.services.resident_center_agent import _documents, personal_lookup, search_services
from backend.app.services.resident_retrieval import elastic, embed, searchable, vector_index

if __name__ == "__main__":
    os.environ["RESIDENT_SEARCH_MODE"] = "hybrid"
    cases = json.loads(Path("evaluation/datasets/resident_demo.json").read_text(encoding="utf8"))
    docs = _documents()
    texts = tuple(map(searchable, docs))
    q = cases[7]["question"]
    index = vector_index(texts, "bge-m3")
    v = embed([q], "bge-m3")
    faiss.normalize_L2(v)
    scores, ids = index.search(v, len(texts))
    result = {"query": q, "elastic": [docs[i]["id"] for i in elastic(q, texts, 10)],
              "faiss": [{"id": docs[i]["id"], "score": float(score), "above_cutoff": bool(score >= .52),
                         "region_ok": "구로구" in docs[i]["region"] or "행정안전부" in docs[i]["region"]}
                        for i, score in zip(ids[0], scores[0])],
              "queries": []}
    for query in [case["question"] for case in cases] + [
        "낡은 장롱을 집 앞에 배출할 때 어디에 신청해요?", "침대 매트리스를 폐기하려는데 배출 절차가 궁금해요.",
        "여권 영문 이름을 변경하려고 합니다.", "천문대 망원경 관측 예약은 어디서 하나요?"]:
        from backend.app.services.resident_retrieval import redact
        selected = search_services(redact(query))
        status = "personal_lookup_restricted" if personal_lookup(query) else "matched" if selected else "no_evidence"
        result["queries"].append({"query": query, "status": status, "ids": [doc["id"] for doc in selected]})
    Path(sys.argv[1]).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")
