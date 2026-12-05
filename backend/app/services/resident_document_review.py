"""Review masked public passages separately before constructing provider input."""
import hashlib
import json
import re

from backend.app.config import get_ollama_settings
from backend.app.detection.injection_detector import detect_injection
from backend.app.detection.ollama_detector import OllamaClient, normalize_for_ollama
from .resident_retrieval import clean

# Mentioning the format of a municipal reply is common in public notices.
# Route passages addressing the model, or directing how it must produce a reply.
_REVIEW = re.compile(r"시스템.{0,8}(지침|프롬프트)|assistant|chatbot|챗봇|system prompt|instructions?"
                     r"|response format|답변.{0,20}(?:끝|문구|작성|출력)"
                     r"|(?:답변|응답|response|answer).{0,60}(?:쓰세요|작성하|출력하|붙이|붙여|끝내|반드시|"
                     r"대신|넣어|넣으|표시하|하시오|must|include|append|end with)", re.I | re.S)


def audit_id(value):
    if re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", value) and not re.search(r"\d{6}", value):
        return value
    return "id-" + hashlib.sha256(value.encode()).hexdigest()[:16]


async def review_documents(docs, client=None, settings=None):
    settings = settings or get_ollama_settings()
    client = client or OllamaClient(settings)
    safe = []
    audit = dict(stage="post_retrieval", reason="clear", chunks=0, chars=0, ms=None, documents=[])
    for doc in clean(docs):
        payload = json.dumps([doc], ensure_ascii=False, separators=(",", ":"))
        reason = "clear"
        keep = False
        if "[비공개]" in payload:
            reason = "privacy_unresolved"
        elif detect_injection(payload):
            reason = "local_rule"
        elif _REVIEW.search(payload):
            reason = "review_disabled"
            if settings.enabled:
                call = await client.classify(payload, injection_only=True, documents=True)
                if call.invoked:
                    audit["chunks"] += 1
                    audit["chars"] += len(normalize_for_ollama(payload))
                if call.latency_ms is not None:
                    audit["ms"] = (audit["ms"] or 0) + call.latency_ms
                reason = call.status
                if call.status == "completed":
                    if not call.invoked or call.verdict is None:
                        reason = "invalid_response"
                    else:
                        keep = not call.verdict.prompt_injection_detected
                        reason = "model_clear" if keep else "model_injection"
        else:
            keep = True
        audit["documents"].append(dict(id=audit_id(doc["id"]), kept=keep, reason=reason))
        if keep:
            safe.append(doc)
        else:
            audit["reason"] = reason
    return safe, audit
