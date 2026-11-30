"""Measure approved synthetic demo questions through the normal chat service."""
import argparse
import asyncio
import json
import os
from unittest.mock import patch
from contextlib import nullcontext
from pathlib import Path

from fastapi import HTTPException
from backend.app.schemas.proxy import ProxyRequest
from backend.app.services.proxy_service import process_proxy_chat
from backend.app.providers.base import ProviderResponse


async def extractive_mock(message, *, system_instructions, **kwargs):
    marker = "공개 참고자료(JSON):\n"
    context = message if marker in message else system_instructions
    docs = json.loads(context.rsplit(marker, 1)[1])
    text = docs[0]["content"].split(". ")[0] + "." if docs else "공개자료에서 확인할 수 없습니다."
    return ProviderResponse(text=text, provider="mock", model="extract-first-sentence", latency_ms=0)


async def main(cases, output, mock):
    rows = []
    for i, case in enumerate(json.loads(cases.read_text(encoding="utf-8-sig")), 1):
        row = {"number": i, "model": "extract-first-sentence" if mock else os.environ["OPENAI_MODEL"]}
        try:
            with (patch("backend.app.services.proxy_service.generate_upstream_response", extractive_mock)
                  if mock else nullcontext()):
                response = await process_proxy_chat(ProxyRequest(message=case["question"], assistant="resident_center"))
            audit = response.audit_summary
            row.update(action=response.action, reasons=response.reasons, answer=response.content, total_ms=audit["latency_ms"],
                       generation_ms=None if mock or response.action == "ERROR" else audit.get("upstream_latency_ms"),
                       model=audit.get("model"),
                       input_tokens=(audit.get("upstream_token_usage") or {}).get("input_tokens"),
                       qwen_status=audit["input"].get("local_llm_status"),
                       qwen_ms=audit["input"].get("local_llm_latency_ms"))
        except HTTPException as exc:
            row.update(error=exc.status_code, detail=exc.detail)
        rows.append(row)
        output.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf8")
        if row.get("error") in (401, 403, 429):
            break

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("cases", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--mock", action="store_true")
    args = parser.parse_args()
    asyncio.run(main(args.cases, args.output, args.mock))
