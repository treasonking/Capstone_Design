"""Rank the operator-approved public corpus using local search services."""
import hashlib
import json
import os
import re
from functools import lru_cache

import httpx

from backend.app.detection.pii_detector import detect_pii
from backend.app.engine.masking import apply_masking
from backend.app.detection.ollama_detector import normalize_for_ollama
from backend.app.detection.adaptive_detector import unresolved_pii


_CONTACT_WRAP = re.compile(
    r"(?m)^[ ]*(?:연락처|전화번호|휴대전화)[ ]*[:=][ ]*(?P<head>[0-9][0-9 -]*)\r?\n"
    r"(?P<tail>[ ]*[0-9][0-9 -]*)(?=\r?$)"
)
_ADMIN_FIELD = re.compile(r"(?m)(?:^|[;|/])[ ]*(?:문서번호|접수번호)[ ]*[:=][ ]*"
                          r"(?P<id>01[016789][0-9]{7,8})(?=[ ]*(?:[;|/]|\r?$))")


def redact_document(text):
    for match in reversed(list(_CONTACT_WRAP.finditer(text))):
        value = text[match.start("head"):match.end("tail")]
        if (not re.fullmatch(r"01[016789][0-9]{7,8}", re.sub(r"\D", "", value))
                or "  " in value.strip() or re.match(r"\r?\n[ \t]*\d", text[match.end():])):
            return "[비공개]"
        text = text[:match.start("head")] + "[전화번호 마스킹]" + text[match.end("tail"):]
    # An incomplete labelled number followed by another cell cannot be safely segmented.
    for field in re.finditer(r"(?:연락처|전화번호|휴대전화)[ ]*[:=][ ]*([0-9][0-9 -]*)[\t|\r\n]", text):
        if len(re.sub(r"\D", "", field[1])) < 10:
            return "[비공개]"
    if re.search(r"(?m)(?:^|[^0-9])0[ -]?1[ -]?[016789][0-9 -]{0,12}(?:\r?\n|\t|\|)[ \t]*\d", text):
        return "[비공개]"
    # Inspect the gaps independently. An administrative label covers exactly one value.
    parts = []
    start = 0
    for match in _ADMIN_FIELD.finditer(text):
        parts.extend([redact(text[start:match.start("id")]), match["id"]])
        start = match.end("id")
    parts.append(redact(text[start:]))
    return "[비공개]" if "[비공개]" in parts else "".join(parts)


def redact(text):
    text = normalize_for_ollama(text)
    findings = detect_pii(text)
    if any(item.end <= item.start for item in findings):
        return "[비공개]"
    residual = list(text)
    for finding in findings:
        residual[finding.start:finding.end] = "\x00" * (finding.end - finding.start)
    return "[비공개]" if unresolved_pii("".join(residual)) else apply_masking(text, findings)


def clean(value):
    if isinstance(value, dict):
        return {key: redact_document(item) if key == "content" else clean(item) for key, item in value.items()}
    if isinstance(value, list):
        return [clean(item) for item in value]
    return redact(value) if isinstance(value, str) else value


def searchable(doc):
    return " ".join([doc["title"], *doc["keywords"], doc["content"]])


def local_url(port):
    # Both indexes and query embeddings stay on the loopback interface.
    return f"http://127.0.0.1:{port}"


@lru_cache(maxsize=1)
def local_client():
    return httpx.Client(timeout=90, trust_env=False)


def request(method, url, **kwargs):
    response = local_client().request(method, url, **kwargs)
    response.raise_for_status()
    return response.json()


def index_name(texts):
    digest = hashlib.sha256(json.dumps(texts, ensure_ascii=False).encode()).hexdigest()[:24]
    return "resident-public-v1-" + digest


def create_elastic(texts):
    url = local_url(9200) + "/" + index_name(texts)
    try:
        request("PUT", url, json={"mappings": {"properties": {"text": {
            "type": "text", "analyzer": "nori"
        }}}})
    except httpx.HTTPStatusError as exc:
        if exc.response.json().get("error", {}).get("type") != "resource_already_exists_exception":
            raise
    for i, text in enumerate(texts):
        request("PUT", f"{url}/_doc/{i}", json={"text": text})
    request("POST", url + "/_refresh")


def elastic(query, texts, k):
    data = request("POST", local_url(9200) + "/" + index_name(texts) + "/_search",
                   json={"size": k, "_source": False, "query": {"match": {
                       "text": {"query": query, "minimum_should_match": "45%"}
                   }}})
    return [int(hit["_id"]) for hit in data["hits"]["hits"]]


def embed(texts, model):
    import numpy as np
    values = request("POST", local_url(11434) + "/api/embed",
                     json={"model": model, "input": list(texts), "truncate": False,
                           "options": {"num_ctx": 2048, "num_batch": 2048}})
    return np.ascontiguousarray(values["embeddings"], dtype="float32")


@lru_cache(maxsize=2)
def vector_index(texts, model):
    import faiss
    import numpy as np
    vectors = np.concatenate([embed([text], model) for text in texts])
    faiss.normalize_L2(vectors)
    index = faiss.IndexFlatIP(vectors.shape[1])
    index.add(vectors)
    return index


def semantic(query, texts, k):
    import faiss
    model = os.getenv("RESIDENT_EMBED_MODEL", "bge-m3")
    index = vector_index(texts, model)
    vector = embed([query], model)
    faiss.normalize_L2(vector)
    scores, indices = index.search(vector, min(k, len(texts)))
    threshold = float(os.getenv("RESIDENT_MIN_SIMILARITY", "0.52"))
    return [int(i) for i, score in zip(indices[0], scores[0]) if score >= threshold]


def retrieve(query, docs, mode):
    if mode not in {"elastic", "faiss", "hybrid"}:
        raise ValueError("Invalid RESIDENT_SEARCH_MODE")
    k = int(os.getenv("RESIDENT_CANDIDATES", "10"))
    n = int(os.getenv("RESIDENT_CONTEXT_COUNT", "3"))
    if not 1 <= n <= k <= 100:
        raise ValueError("Require 1 <= RESIDENT_CONTEXT_COUNT <= RESIDENT_CANDIDATES <= 100")
    texts = tuple(searchable(doc) for doc in docs)
    scores = {}
    for name, rank in (("elastic", elastic), ("faiss", semantic)):
        if mode in {name, "hybrid"}:
            for position, i in enumerate(rank(query, texts, k), start=1):
                scores[i] = scores.get(i, 0) + 1 / (60 + position)
    if mode == "hybrid":
        # Preserve an explicit service name as a third ranking signal.
        compact = re.sub(r"\s+", "", query).lower()
        exact = [(max((len(word) for word in doc["keywords"]
                       if re.sub(r"\s+", "", word).lower() in compact), default=0), i)
                 for i, doc in enumerate(docs)]
        ranked = sorted(((length, i) for length, i in exact if length), reverse=True)
        for position, (_, i) in enumerate(ranked[:k], start=1):
            scores[i] = scores.get(i, 0) + 1 / (60 + position)
    district = re.search(r"(?:^|\s)([가-힣]{1,5}구)(?:에서|로|에|의|\s|$)", query)
    ordered = sorted(scores, key=scores.get, reverse=True)
    return [docs[i] for i in ordered if not district or district[1] in docs[i]["region"]
            or "행정안전부" in docs[i]["region"]][:n]
