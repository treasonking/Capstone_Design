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


@pytest.mark.parametrize("provider_called", [False, True])
def test_live_probe_requires_generated_answer_and_runs_once(monkeypatch, tmp_path, provider_called):
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_MODEL", "gpt-4.1-mini")
    monkeypatch.setenv("OPENAI_API_KEY", "local-test")
    calls = []

    async def answer(request):
        calls.append(request.message)
        return SimpleNamespace(action="ALLOW", reasons=[], content="안내", audit_summary={
            "latency_ms": 1, "upstream_called": provider_called, "input": {}})

    monkeypatch.setattr(resident_answers, "live_chat", answer)
    cases = tmp_path / "questions.json"
    cases.write_text(json.dumps([{"question": str(i)} for i in range(1, 11)]))
    output = tmp_path / "results.json"
    asyncio.run(resident_answers.main(cases, output, False))
    assert calls == (["6", "1", "2", "3", "4", "5", "7", "8", "9", "10"] if provider_called else ["6"])
    rows = json.loads(output.read_text(encoding="utf8"))
    assert sum(row["status"] == "not_run" for row in rows) == (0 if provider_called else 9)
