"""MockTransport covers deterministic error handling. The live test uses local Qwen."""

import json

import httpx
import pytest

from app.schemas.document import Source
from app.services.ollama_client import Ollama

SOURCE = Source(
    chunk_id="a",
    doc_id="d",
    doc_name="Bảo lưu",
    content="Mẫu HV-BL01",
    page_number=2,
    score=1,
    is_sample=True,
)


@pytest.mark.parametrize(
    ("scenario", "reason"),
    [
        ("missing", "missing_model"),
        ("timeout", "timeout"),
        ("http", "http_error"),
        ("bad_json", "invalid_response"),
        ("wrong_type", "invalid_response"),
        ("unknown", "invalid_citation"),
        ("empty", "invalid_citation"),
        ("ok", "generated"),
    ],
)
async def test_mock_ollama(settings, scenario, reason):
    def mock(request):
        if request.url.path == "/api/version":
            return httpx.Response(200, json={"version": "mock"})
        if request.url.path == "/api/tags":
            name = "qwen2.5:7b-instruct" if scenario == "missing" else settings.ollama_model
            return httpx.Response(200, json={"models": [{"name": name}]})
        payload = json.loads(request.content)
        assert payload["format"]["properties"]["usedChunkIds"]["items"]["enum"] == ["a"]
        assert not payload["stream"] and payload["options"]["temperature"] == 0.1
        if scenario == "timeout":
            raise httpx.ReadTimeout("mock")
        if scenario == "http":
            return httpx.Response(503)
        ids = {"unknown": ["a", "fake"], "empty": [], "wrong_type": "a"}.get(scenario, ["a", "a"])
        raw = (
            "malformed"
            if scenario == "bad_json"
            else json.dumps({"answer": "HV-BL01", "usedChunkIds": ids})
        )
        return httpx.Response(200, json={"message": {"content": raw}})

    async with httpx.AsyncClient(transport=httpx.MockTransport(mock)) as client:
        result = await Ollama(settings, client).generate("Mã đơn?", [SOURCE])
    assert result.reason == reason
    if reason == "generated":
        assert result.sources == [SOURCE] and result.sources[0] is SOURCE
    else:
        assert result.answer is None


@pytest.mark.live
async def test_real_ollama(settings):
    async with httpx.AsyncClient(trust_env=False) as client:
        llm = Ollama(settings, client)
        status = await llm.status()
        assert status.available and status.version
        result = await llm.generate("Mẫu đơn bảo lưu có mã gì?", [SOURCE])
        assert (
            result.reason == "generated"
            and result.sources == [SOURCE]
            and "HV-BL01" in result.answer
        )
