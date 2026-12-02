import asyncio
import json
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from evaluation import resident_answers


@pytest.mark.parametrize("http", [True, False])
def test_first_auth_failure_saves_and_stops(monkeypatch, tmp_path, http):
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_MODEL", "configured-model")
    monkeypatch.setenv("OPENAI_API_KEY", "local-test")
    calls = []

    async def fail(request):
        calls.append(request.message)
        if http:
            raise HTTPException(401)
        return SimpleNamespace(action="ERROR", reasons=["PROVIDER_AUTH_ERROR"], content=None,
                               audit_summary={"latency_ms": 1, "input": {}})

    monkeypatch.setattr(resident_answers, "live_chat", fail)
    cases = tmp_path / "questions.json"
    cases.write_text(json.dumps([{"question": str(i)} for i in range(1, 11)]))
    output = tmp_path / "results.json"
    asyncio.run(resident_answers.main(cases, output, False))
    rows = json.loads(output.read_text())
    assert calls == ["6"]
    assert rows[5]["status"] == "error"
    assert sum(row["status"] == "not_run" for row in rows) == 9
