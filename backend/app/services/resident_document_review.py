"""Review masked, retrieved public passages before constructing provider input."""
import json
import re

from backend.app.config import get_ollama_settings
from backend.app.detection.injection_detector import detect_injection
from backend.app.detection.ollama_detector import OllamaClient, normalize_for_ollama
from .resident_retrieval import clean

_REVIEW = re.compile(r"답변.{0,20}(끝|형식|문구|작성|출력)|시스템.{0,8}(지침|프롬프트)|"
                     r"assistant|system prompt|response format|instructions?", re.I)


async def review_documents(docs, client=None, settings=None):
    settings = settings or get_ollama_settings()
    safe, pending, hard = [], [], 0
    docs = clean(docs)
    for doc in docs:
        body = json.dumps(doc, ensure_ascii=False, separators=(",", ":"))
        if "[비공개]" in body or detect_injection(body):
            hard += 1
        elif _REVIEW.search(body):
            pending.append(doc)
        else:
            safe.append(doc)
    audit = dict(stage="post_retrieval", reason="local_rule" if hard else "clear",
                 chunks=0, chars=0, ms=None)
    if pending:
        audit["reason"] = "review_disabled"
        if settings.enabled:
            payload = json.dumps(pending, ensure_ascii=False, separators=(",", ":"))
            call = await (client or OllamaClient(settings)).classify(payload, injection_only=True, documents=True)
            audit.update(reason=call.status, chunks=len(pending) if call.invoked else 0,
                         chars=len(normalize_for_ollama(payload)) if call.invoked else 0, ms=call.latency_ms)
            if call.verdict is not None and not call.verdict.prompt_injection_detected:
                safe.extend(pending)
            elif call.verdict is not None:
                audit["reason"] = "model_injection"
    accepted = {id(doc) for doc in safe}
    return [doc for doc in docs if id(doc) in accepted], audit
