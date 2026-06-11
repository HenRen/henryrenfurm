# Tests for WBS 1A.3.1–1A.3.4 — OllamaClient + model_manager + health endpoint
import json
from typing import AsyncGenerator
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from fastapi.testclient import TestClient

from ollama.client import OllamaClient, OllamaError


# ── Helpers ───────────────────────────────────────────────────────

def _mock_response(status: int, body: dict) -> httpx.Response:
    return httpx.Response(
        status_code=status,
        content=json.dumps(body).encode(),
        headers={"content-type": "application/json"},
    )


class _FakeStreamLines:
    """Simulates httpx async line iterator for generate_stream tests."""

    def __init__(self, lines):
        self._lines = lines

    def __aiter__(self):
        return self._gen()

    async def _gen(self):
        for line in self._lines:
            yield line


# ── OllamaClient.chat ─────────────────────────────────────────────

@pytest.mark.asyncio
async def test_chat_returns_content():
    client = OllamaClient()
    mock_resp = _mock_response(200, {"message": {"content": "Hallo wereld"}})
    with patch("httpx.AsyncClient.post", new_callable=AsyncMock, return_value=mock_resp):
        result = await client.chat("llama3.2:8b", [{"role": "user", "content": "Hallo"}])
    assert result == "Hallo wereld"


@pytest.mark.asyncio
async def test_chat_raises_on_error():
    client = OllamaClient()
    mock_resp = _mock_response(500, {"error": "model not found"})
    with patch("httpx.AsyncClient.post", new_callable=AsyncMock, return_value=mock_resp):
        with pytest.raises(OllamaError, match="model not found"):
            await client.chat("bad-model", [])


# ── OllamaClient.generate ─────────────────────────────────────────

@pytest.mark.asyncio
async def test_generate_returns_response():
    client = OllamaClient()
    mock_resp = _mock_response(200, {"response": "Dit is een antwoord."})
    with patch("httpx.AsyncClient.post", new_callable=AsyncMock, return_value=mock_resp):
        result = await client.generate("llama3.2:8b", "Wat is AI?")
    assert result == "Dit is een antwoord."


# ── OllamaClient.embed ────────────────────────────────────────────

@pytest.mark.asyncio
async def test_embed_returns_vector():
    client = OllamaClient()
    vector = [0.1, 0.2, 0.3] * 256  # 768-dim
    mock_resp = _mock_response(200, {"embedding": vector})
    with patch("httpx.AsyncClient.post", new_callable=AsyncMock, return_value=mock_resp):
        result = await client.embed("nomic-embed-text", "test tekst")
    assert len(result) == 768
    assert result[0] == pytest.approx(0.1)


# ── OllamaClient.generate_stream ─────────────────────────────────

@pytest.mark.asyncio
async def test_generate_stream_yields_fragments():
    client = OllamaClient()

    stream_lines = [
        json.dumps({"response": "Hallo", "done": False}),
        json.dumps({"response": " wereld", "done": False}),
        json.dumps({"response": "", "done": True}),
    ]

    mock_stream_ctx = MagicMock()
    mock_stream_ctx.__aenter__ = AsyncMock(return_value=mock_stream_ctx)
    mock_stream_ctx.__aexit__ = AsyncMock(return_value=False)
    mock_stream_ctx.is_error = False
    mock_stream_ctx.aiter_lines = MagicMock(return_value=_FakeStreamLines(stream_lines))

    with patch("httpx.AsyncClient.stream", return_value=mock_stream_ctx):
        fragments = []
        async for fragment in client.generate_stream("llama3.2:8b", "Zeg hallo"):
            fragments.append(fragment)

    assert fragments == ["Hallo", " wereld"]


# ── OllamaClient.health ───────────────────────────────────────────

@pytest.mark.asyncio
async def test_health_ok():
    client = OllamaClient()
    version_resp = _mock_response(200, {"version": "0.3.1"})
    models_resp = _mock_response(200, {"models": [{"name": "llama3.2:8b"}, {"name": "nomic-embed-text"}]})

    call_count = 0

    async def fake_get(url, **kwargs):
        nonlocal call_count
        call_count += 1
        if "version" in url:
            return version_resp
        return models_resp

    with patch("httpx.AsyncClient.get", new_callable=AsyncMock, side_effect=fake_get):
        result = await client.health()

    assert result["status"] == "ok"
    assert result["version"] == "0.3.1"
    assert "llama3.2:8b" in result["models"]


@pytest.mark.asyncio
async def test_health_unavailable_on_connection_error():
    client = OllamaClient()
    with patch(
        "httpx.AsyncClient.get",
        new_callable=AsyncMock,
        side_effect=httpx.ConnectError("connection refused"),
    ):
        result = await client.health()

    assert result["status"] == "unavailable"
    assert "error" in result


# ── GET /api/v1/ollama/health endpoint ───────────────────────────

@pytest.fixture
def app_client():
    from main import app
    return TestClient(app)


def test_ollama_health_endpoint_returns_structure(app_client):
    with patch(
        "api.ollama_health.OllamaClient.health",
        new_callable=AsyncMock,
        return_value={"status": "ok", "version": "0.3.1", "models": ["llama3.2:8b"]},
    ), patch(
        "api.ollama_health.model_status",
        new_callable=AsyncMock,
        return_value={"llama3.2:8b": True, "nomic-embed-text": True, "mistral:7b": False},
    ):
        resp = app_client.get("/api/v1/ollama/health")

    assert resp.status_code == 200
    body = resp.json()
    assert body["ollama"]["status"] == "ok"
    assert "host" in body
    assert "ram_total_gb" in body["host"]
