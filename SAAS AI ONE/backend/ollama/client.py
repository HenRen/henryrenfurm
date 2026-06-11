# WBS 1A.3.1–1A.3.3 — OllamaClient: wraps Ollama REST API
import json
from typing import AsyncGenerator, Dict, List, Optional

import httpx
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)


class OllamaError(Exception):
    """Raised when the Ollama API returns an error or is unreachable."""


_RETRY_POLICY = dict(
    retry=retry_if_exception_type((httpx.ConnectError, httpx.TimeoutException)),
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=30),
    reraise=True,
)


class OllamaClient:
    """Async client for the Ollama local LLM API.

    All methods share a single httpx.AsyncClient per call (stateless).
    Timeout and base_url are configurable so tests can point to a mock server.
    """

    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        timeout: float = 120.0,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout

    # ── Internal helpers ──────────────────────────────────────────

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=self._base_url,
            timeout=self._timeout,
        )

    @staticmethod
    def _raise_for_ollama(response: httpx.Response) -> None:
        if response.is_error:
            try:
                detail = response.json().get("error", response.text)
            except Exception:
                detail = response.text
            raise OllamaError(f"Ollama {response.status_code}: {detail}")

    # ── Chat (WBS 1A.3.1) ─────────────────────────────────────────

    @retry(**_RETRY_POLICY)
    async def chat(
        self,
        model: str,
        messages: List[Dict],
        temperature: float = 0.3,
        num_ctx: int = 4096,
    ) -> str:
        """Single-turn chat completion — returns the assistant text."""
        async with self._client() as client:
            resp = await client.post(
                "/api/chat",
                json={
                    "model": model,
                    "messages": messages,
                    "stream": False,
                    "options": {"temperature": temperature, "num_ctx": num_ctx},
                },
            )
        self._raise_for_ollama(resp)
        return resp.json()["message"]["content"]

    # ── Generate (WBS 1A.3.1) ─────────────────────────────────────

    @retry(**_RETRY_POLICY)
    async def generate(
        self,
        model: str,
        prompt: str,
        system: Optional[str] = None,
        temperature: float = 0.3,
        num_ctx: int = 4096,
    ) -> str:
        """Single-turn text generation — returns the response text."""
        payload: Dict = {
            "model": model,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": temperature, "num_ctx": num_ctx},
        }
        if system:
            payload["system"] = system
        async with self._client() as client:
            resp = await client.post("/api/generate", json=payload)
        self._raise_for_ollama(resp)
        return resp.json()["response"]

    # ── Streaming (WBS 1A.3.2) ────────────────────────────────────

    async def generate_stream(
        self,
        model: str,
        prompt: str,
        system: Optional[str] = None,
        temperature: float = 0.3,
        num_ctx: int = 4096,
    ) -> AsyncGenerator[str, None]:
        """Streaming text generation — yields text fragments as they arrive.

        No retry here: streaming is already in progress when a failure occurs.
        Callers should handle OllamaError and fall back to OpenAI if needed.
        """
        payload: Dict = {
            "model": model,
            "prompt": prompt,
            "stream": True,
            "options": {"temperature": temperature, "num_ctx": num_ctx},
        }
        if system:
            payload["system"] = system

        async with self._client() as client:
            async with client.stream("POST", "/api/generate", json=payload) as resp:
                if resp.is_error:
                    body = await resp.aread()
                    try:
                        detail = json.loads(body).get("error", body.decode())
                    except Exception:
                        detail = body.decode()
                    raise OllamaError(f"Ollama stream {resp.status_code}: {detail}")

                async for line in resp.aiter_lines():
                    if not line:
                        continue
                    try:
                        data = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if fragment := data.get("response"):
                        yield fragment
                    if data.get("done"):
                        break

    # ── Embed (WBS 1A.3.1) ────────────────────────────────────────

    @retry(**_RETRY_POLICY)
    async def embed(self, model: str, text: str) -> List[float]:
        """Compute a text embedding using a local Ollama model.

        For nomic-embed-text this returns a 768-dimensional vector.
        """
        async with self._client() as client:
            resp = await client.post(
                "/api/embeddings",
                json={"model": model, "prompt": text},
            )
        self._raise_for_ollama(resp)
        return resp.json()["embedding"]

    # ── Model management (WBS 1A.2.4 support) ────────────────────

    @retry(**_RETRY_POLICY)
    async def list_models(self) -> List[Dict]:
        """Return list of locally available models."""
        async with self._client() as client:
            resp = await client.get("/api/tags")
        self._raise_for_ollama(resp)
        return resp.json().get("models", [])

    @retry(**_RETRY_POLICY)
    async def pull_model(self, model: str) -> None:
        """Download a model — blocks until complete."""
        async with self._client() as client:
            resp = await client.post(
                "/api/pull",
                json={"name": model, "stream": False},
                timeout=3600.0,  # large models can take an hour
            )
        self._raise_for_ollama(resp)

    @retry(**_RETRY_POLICY)
    async def delete_model(self, model: str) -> None:
        """Remove a locally stored model."""
        async with self._client() as client:
            resp = await client.request(
                "DELETE",
                "/api/delete",
                json={"name": model},
            )
        self._raise_for_ollama(resp)

    # ── Health (WBS 1A.3.4) ───────────────────────────────────────

    async def health(self) -> Dict:
        """Return basic health info — version + available models.

        Does NOT use the retry decorator so callers get a fast failure
        when checking availability for provider selection (1A.9.4).
        """
        try:
            async with httpx.AsyncClient(
                base_url=self._base_url, timeout=5.0
            ) as client:
                version_resp = await client.get("/api/version")
                models_resp = await client.get("/api/tags")
            if version_resp.is_error or models_resp.is_error:
                return {"status": "unavailable", "error": f"HTTP {version_resp.status_code}"}
            return {
                "status": "ok",
                "version": version_resp.json().get("version"),
                "models": [m["name"] for m in models_resp.json().get("models", [])],
            }
        except (httpx.ConnectError, httpx.TimeoutException) as exc:
            return {"status": "unavailable", "error": str(exc)}
