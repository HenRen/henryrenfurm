"""
Tests voor WBS 1.2.1 — POST /api/v1/chat/completions (SSE streaming).
OpenAI/Ollama en Supabase zijn volledig gemockt.

Vanaf WBS 1A.9.5 gebruikt het endpoint get_llm_provider() als dependency.
Tests overriden die dependency i.p.v. AsyncOpenAI direct te patchen.
"""
import json
from typing import Optional
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi import HTTPException, status

import pytest
from fastapi.testclient import TestClient

from core.config import Settings, get_settings
from core.database import get_supabase
from core.tenant import TenantContext, get_current_tenant
from api.chat import get_llm_provider
from main import app

# ── Fixtures ──────────────────────────────────────────────────────────────────

TENANT_CTX = TenantContext(
    user_id="user-uuid-1",
    email="test@acme.nl",
    tenant_id="tenant-uuid-1",
    tenant_slug="acme-bv",
    stripe_status="active",
    role="owner",
)

CONV_ID = "conv-uuid-1"

BASE_SETTINGS = Settings(
    supabase_url="https://example.supabase.co",
    supabase_service_role_key="service-key",
    jwt_secret="test-secret",
    openai_api_key="sk-test",
)

NO_OPENAI_SETTINGS = Settings(
    supabase_url="https://example.supabase.co",
    supabase_service_role_key="service-key",
    jwt_secret="test-secret",
    openai_api_key="",
)


def _make_supabase_mock(conversation_id: str = CONV_ID) -> MagicMock:
    """Returns a Supabase client mock wired for the chat flow."""
    mock = MagicMock()

    # All .insert().execute() calls return the conversation row.
    # (messages.insert return value is never read, so this is safe.)
    (
        mock.table.return_value
        .insert.return_value
        .execute.return_value
    ) = MagicMock(data=[{"id": conversation_id}])

    # conversations.select (existing check) → found
    (
        mock.table.return_value
        .select.return_value
        .eq.return_value
        .eq.return_value
        .maybeSingle.return_value
        .execute.return_value
    ) = MagicMock(data={"id": conversation_id})

    # messages.select (context load) → empty history
    (
        mock.table.return_value
        .select.return_value
        .eq.return_value
        .order.return_value
        .limit.return_value
        .execute.return_value
    ) = MagicMock(data=[])

    return mock


class _FakeStreamChunk:
    """Mimics an OpenAI streaming chunk with a single choice delta."""
    def __init__(self, text: str) -> None:
        delta = MagicMock()
        delta.content = text
        choice = MagicMock()
        choice.delta = delta
        self.choices = [choice]


class _FakeAsyncStream:
    """
    A proper async-iterable that mimics the OpenAI streaming response.
    Setting __aiter__ on an AsyncMock instance doesn't work because Python
    resolves dunder methods on the type, not the instance.
    """
    def __init__(self, chunks: list[str]) -> None:
        self._chunks = [_FakeStreamChunk(t) for t in chunks]

    def __aiter__(self):
        return self._generate()

    async def _generate(self):
        for chunk in self._chunks:
            yield chunk


def _make_openai_stream(chunks: list[str]) -> _FakeAsyncStream:
    """Returns a properly async-iterable stream mock."""
    return _FakeAsyncStream(chunks)


@pytest.fixture(autouse=True)
def _clear_dependency_overrides():
    """Ensure app.dependency_overrides is cleared after every test
    so that auth mocks don't leak into other test modules."""
    yield
    app.dependency_overrides.clear()


def _make_provider_mock(chunks: list[str]) -> MagicMock:
    """Returns a BaseLLMProvider mock that streams the given chunks."""

    class _FakeProviderStream:
        def __init__(self, items: list[str]) -> None:
            self._items = items

        def __aiter__(self):
            return self._aiter()

        async def _aiter(self):
            for item in self._items:
                yield item

    provider = MagicMock()
    provider.stream = AsyncMock(return_value=_FakeProviderStream(chunks))
    return provider


def _client_with(
    settings: Settings,
    supabase: MagicMock,
    provider: Optional[MagicMock] = None,
) -> TestClient:
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_supabase] = lambda: supabase
    app.dependency_overrides[get_current_tenant] = lambda: TENANT_CTX
    if provider is not None:
        app.dependency_overrides[get_llm_provider] = lambda: provider
    return TestClient(app, raise_server_exceptions=False)


def _parse_sse(text: str) -> list[dict]:
    """Parses an SSE response body into a list of data objects."""
    events = []
    for line in text.splitlines():
        if line.startswith("data: "):
            events.append(json.loads(line[6:]))
    return events


# ── Tests ──────────────────────────────────────────────────────────────────────

class TestChatCompletionsNewConversation:
    def test_creates_conversation_and_streams_response(self) -> None:
        """No conversation_id → new conversation created, chunks streamed."""
        supabase = _make_supabase_mock()
        provider = _make_provider_mock(["Hallo", " daar", "!"])
        client = _client_with(BASE_SETTINGS, supabase, provider=provider)

        response = client.post(
            "/api/v1/chat/completions",
            json={"message": "Hallo assistent"},
        )

        assert response.status_code == 200
        assert "text/event-stream" in response.headers["content-type"]

        events = _parse_sse(response.text)
        chunks = [e for e in events if e["type"] == "chunk"]
        done = [e for e in events if e["type"] == "done"]

        assert len(chunks) == 3
        assert chunks[0]["content"] == "Hallo"
        assert len(done) == 1
        assert done[0]["conversation_id"] == CONV_ID


class TestChatCompletionsExistingConversation:
    def test_uses_existing_conversation(self) -> None:
        """Passing a valid conversation_id reuses the conversation."""
        supabase = _make_supabase_mock()
        provider = _make_provider_mock(["OK"])
        client = _client_with(BASE_SETTINGS, supabase, provider=provider)

        response = client.post(
            "/api/v1/chat/completions",
            json={"message": "Vervolg vraag", "conversation_id": CONV_ID},
        )

        assert response.status_code == 200
        events = _parse_sse(response.text)
        assert any(e["type"] == "done" and e["conversation_id"] == CONV_ID for e in events)


class TestChatCompletionsNotFound:
    def test_unknown_conversation_id_returns_404(self) -> None:
        """An unrecognised conversation_id for this tenant returns 404."""
        supabase = _make_supabase_mock()
        # Override the existence check to return nothing
        (
            supabase.table.return_value
            .select.return_value
            .eq.return_value
            .eq.return_value
            .maybeSingle.return_value
            .execute.return_value
        ) = MagicMock(data=None)

        client = _client_with(BASE_SETTINGS, supabase)

        response = client.post(
            "/api/v1/chat/completions",
            json={"message": "Hallo", "conversation_id": "unknown-id"},
        )

        assert response.status_code == 404
        assert response.json()["detail"]["code"] == "CONVERSATION_NOT_FOUND"


class TestChatCompletionsNoOpenAI:
    def test_returns_503_when_openai_not_configured(self) -> None:
        """get_llm_provider raises 503 when no provider is available."""
        supabase = _make_supabase_mock()

        def _no_provider():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail={"error": "Geen provider", "code": "OPENAI_NOT_CONFIGURED"},
            )

        app.dependency_overrides[get_supabase] = lambda: supabase
        app.dependency_overrides[get_current_tenant] = lambda: TENANT_CTX
        app.dependency_overrides[get_llm_provider] = _no_provider

        client = TestClient(app, raise_server_exceptions=False)
        response = client.post(
            "/api/v1/chat/completions",
            json={"message": "Test"},
        )

        assert response.status_code == 503
        assert response.json()["detail"]["code"] == "OPENAI_NOT_CONFIGURED"


class TestChatCompletionsValidation:
    def test_empty_message_returns_422(self) -> None:
        """An empty message string must be rejected by Pydantic."""
        supabase = _make_supabase_mock()
        client = _client_with(BASE_SETTINGS, supabase)

        response = client.post(
            "/api/v1/chat/completions",
            json={"message": ""},
        )

        assert response.status_code == 422
