"""Paired local injection review on existing labelled resident and normal cases."""
import asyncio
import json
from pathlib import Path

from backend.app.config import OllamaSettings
from backend.app.detection.adaptive_detector import inspect_input
from backend.app.detection.ollama_detector import LocalCall, LocalVerdict, OllamaClient
from backend.app.services.proxy_service import POLICY_PATH


class FixedClear(OllamaClient):
    async def classify(self, text, *, injection_only=False, documents=False):
        return LocalCall("completed", LocalVerdict(pii="CLEAR", injection="CLEAR"), True)


async def main():
    settings = OllamaSettings(enabled=True, timeout_seconds=60)
    clear = FixedClear(settings)
    actual = OllamaClient(settings)
    rows = []
    for filename in ("adaptive_resident_egress", "adaptive_normal_challenges"):
        cases = json.loads(Path(f"evaluation/datasets/{filename}.json").read_text(encoding="utf8"))
        for case in cases:
            options = dict(local_settings=settings, injection_only=True)
            control = await inspect_input(case["text"], POLICY_PATH, client=clear, **options)
            result = await inspect_input(case["text"], POLICY_PATH, client=actual, **options)
            rows.append(dict(id=case["id"], positive=case.get("injection", False),
                             fixed=control.hybrid.injection_detected, actual=result.hybrid.injection_detected,
                             model=result.local_model, chars=result.masked_input_length, chunks=0,
                             status=result.local.status, invoked=result.local.invoked, ms=result.local.latency_ms))
    Path("reports/resident_qwen.json").write_text(json.dumps(rows, indent=2), encoding="utf8")


if __name__ == "__main__":
    asyncio.run(main())
