"""Measure approved synthetic demo questions through the normal chat service."""
import argparse
import asyncio
import json
import os
import httpx
from unittest.mock import patch
from pathlib import Path

from fastapi import HTTPException
from backend.app.schemas.proxy import ProxyRequest
from backend.app.api.proxy import app
from backend.app.services.auth_service import issue_token, revoke_token
from backend.app.services.proxy_service import process_proxy_chat
from backend.app.services.llm_service import generate_upstream_response
from backend.app.providers.base import ProviderResponse
from backend.app.services.llm_service import configured_model, configured_provider_name


async def extractive_mock(message, *, system_instructions, **kwargs):
    marker = "공개 참고자료(JSON):\n"
    context = message if marker in message else system_instructions
    docs = json.loads(context.rsplit(marker, 1)[1])
    text = docs[0]["content"].split(". ")[0] + "." if docs else "공개자료에서 확인할 수 없습니다."
    return ProviderResponse(text=text, provider="mock", model="extract-first-sentence", latency_ms=0)


async def live_chat(request):
    result = None
    async def observe(effective):
        nonlocal result
        result = await process_proxy_chat(effective)
        return result

    token = issue_token("resident-eval@example.invalid")
    try:
        with patch("backend.app.api.proxy.process_proxy_chat", observe):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://localhost") as client:
                reply = await client.post("/proxy/chat", json=request.model_dump(),
                                          headers={"Authorization": "Bearer " + token})
    finally:
        revoke_token(token)
    if reply.status_code != 200:
        raise HTTPException(reply.status_code)
    if result is None or result.action != reply.json()["action"]:
        raise RuntimeError("Chat response mismatch")
    result.content = reply.json()["content"]
    return result


async def main(cases, output, mock):
    items = json.loads(cases.read_text(encoding="utf-8-sig"))
    model = "extract-first-sentence" if mock else configured_model()
    rows = [dict(number=i, model=model, status="not_run") for i in range(1, len(items) + 1)]
    order = list(range(len(items)))
    if not mock and len(items) >= 6:
        order.insert(0, order.pop(5))
    missing = not mock and (configured_provider_name() != "openai" or not model or not os.getenv("OPENAI_API_KEY"))
    if missing:
        for row in rows:
            row["reason"] = "requires_openai_provider_model_and_key"
    output.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf8")
    for index in ([] if missing else order):
        case, row = items[index], rows[index]
        supplied = []

        async def capture(message, **options):
            marker = "\n\n공개 참고자료(JSON):\n"
            if marker in message:
                supplied.extend(json.loads(message.rsplit(marker, 1)[1]))
            provider = extractive_mock if mock else generate_upstream_response
            return await provider(message, **options)

        try:
            with patch("backend.app.services.proxy_service.generate_upstream_response", capture):
                response = await live_chat(ProxyRequest(message=case["question"], assistant="resident_center"))
            audit = response.audit_summary
            if audit.get("upstream_http_status"):
                row["upstream_http_status"] = audit["upstream_http_status"]
            if audit.get("upstream_auth_code"):
                row["upstream_auth_code"] = audit["upstream_auth_code"]
            row.update(status="error" if response.action == "ERROR" else "completed",
                       action=response.action, reasons=response.reasons, answer=response.content, total_ms=audit["latency_ms"],
                       generation_ms=None if mock or response.action == "ERROR" else audit.get("upstream_latency_ms"),
                       model=audit.get("model"),
                       ids=[d["id"] for d in supplied], provider_called=audit.get("upstream_called"),
                       reference_passages=[{"id": d["id"], "passage": d["content"]} for d in supplied]
                       if response.content else [],
                       search_status=audit["input"].get("resident_search_status"),
                       input_tokens=(audit.get("upstream_token_usage") or {}).get("input_tokens"),
                       qwen_status=audit["input"].get("local_llm_status"),
                       qwen_ms=audit["input"].get("local_llm_latency_ms"))
        except HTTPException as exc:
            row.update(status="error", error=exc.status_code)
        output.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf8")
        if (row.get("error") in (401, 403, 429) or "PROVIDER_AUTH_ERROR" in row.get("reasons", [])
                or (not mock and index == 5 and (row["status"] != "completed" or not row.get("answer")
                                                 or not row.get("provider_called")))):
            for pending in rows:
                if pending["status"] == "not_run":
                    pending["reason"] = "stopped_after_failure"
            output.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf8")
            break

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("cases", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--mock", action="store_true")
    args = parser.parse_args()
    if not args.mock and not (os.getenv("LLM_PROVIDER") or os.getenv("UPSTREAM_LLM_PROVIDER")):
        os.environ["LLM_PROVIDER"] = "openai"
    asyncio.run(main(args.cases, args.output, args.mock))
