"""
Tests voor WBS 1.2.2 — Conversation CRUD:
  GET  /api/v1/chat/conversations
  GET  /api/v1/chat/conversations/{id}
  DELETE /api/v1/chat/conversations/{id}
"""
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from core.config import Settings, get_settings
from core.database import get_supabase
from core.tenant import TenantContext, get_current_tenant
from main import app

TENANT_CTX = TenantContext(
    user_id="user-uuid-1",
    email="test@acme.nl",
    tenant_id="tenant-uuid-1",
    tenant_slug="acme-bv",
    stripe_status="active",
    role="owner",
)

SETTINGS = Settings(
    supabase_url="https://example.supabase.co",
    supabase_service_role_key="service-key",
    jwt_secret="test-secret",
)

CONV_ROW = {
    "id": "conv-1",
    "title": "Test gesprek",
    "created_at": "2026-06-12T00:00:00Z",
    "updated_at": "2026-06-12T00:00:00Z",
}

MSG_ROWS = [
    {"id": "msg-1", "role": "user",      "content": "Hallo",   "created_at": "2026-06-12T00:00:01Z"},
    {"id": "msg-2", "role": "assistant", "content": "Hi daar", "created_at": "2026-06-12T00:00:02Z"},
]


@pytest.fixture(autouse=True)
def _clear_dependency_overrides():
    yield
    app.dependency_overrides.clear()


def _client_with(supabase: MagicMock) -> TestClient:
    app.dependency_overrides[get_settings] = lambda: SETTINGS
    app.dependency_overrides[get_supabase] = lambda: supabase
    app.dependency_overrides[get_current_tenant] = lambda: TENANT_CTX
    return TestClient(app)


class TestListConversations:
    def test_returns_conversations(self) -> None:
        mock = MagicMock()
        (
            mock.table.return_value
            .select.return_value
            .eq.return_value
            .order.return_value
            .execute.return_value
        ) = MagicMock(data=[CONV_ROW])

        client = _client_with(mock)
        response = client.get("/api/v1/chat/conversations")

        assert response.status_code == 200
        body = response.json()
        assert body["meta"]["count"] == 1
        assert body["data"][0]["id"] == "conv-1"

    def test_empty_list(self) -> None:
        mock = MagicMock()
        (
            mock.table.return_value
            .select.return_value
            .eq.return_value
            .order.return_value
            .execute.return_value
        ) = MagicMock(data=[])

        client = _client_with(mock)
        response = client.get("/api/v1/chat/conversations")

        assert response.status_code == 200
        assert response.json()["meta"]["count"] == 0


class TestGetConversation:
    def test_returns_conversation_with_messages(self) -> None:
        mock = MagicMock()
        # Conversation existence check
        (
            mock.table.return_value
            .select.return_value
            .eq.return_value
            .eq.return_value
            .maybeSingle.return_value
            .execute.return_value
        ) = MagicMock(data=CONV_ROW)
        # Messages
        (
            mock.table.return_value
            .select.return_value
            .eq.return_value
            .order.return_value
            .execute.return_value
        ) = MagicMock(data=MSG_ROWS)

        client = _client_with(mock)
        response = client.get("/api/v1/chat/conversations/conv-1")

        assert response.status_code == 200
        body = response.json()["data"]
        assert body["id"] == "conv-1"
        assert len(body["messages"]) == 2
        assert body["messages"][0]["role"] == "user"

    def test_not_found_returns_404(self) -> None:
        mock = MagicMock()
        (
            mock.table.return_value
            .select.return_value
            .eq.return_value
            .eq.return_value
            .maybeSingle.return_value
            .execute.return_value
        ) = MagicMock(data=None)

        client = _client_with(mock)
        response = client.get("/api/v1/chat/conversations/unknown")

        assert response.status_code == 404
        assert response.json()["detail"]["code"] == "CONVERSATION_NOT_FOUND"


class TestDeleteConversation:
    def test_deletes_existing_conversation(self) -> None:
        mock = MagicMock()
        # Ownership check → found
        (
            mock.table.return_value
            .select.return_value
            .eq.return_value
            .eq.return_value
            .maybeSingle.return_value
            .execute.return_value
        ) = MagicMock(data={"id": "conv-1"})
        # Delete call
        (
            mock.table.return_value
            .delete.return_value
            .eq.return_value
            .execute.return_value
        ) = MagicMock(data=[])

        client = _client_with(mock)
        response = client.delete("/api/v1/chat/conversations/conv-1")

        assert response.status_code == 200
        assert response.json()["data"]["deleted"] is True

    def test_delete_not_found_returns_404(self) -> None:
        mock = MagicMock()
        (
            mock.table.return_value
            .select.return_value
            .eq.return_value
            .eq.return_value
            .maybeSingle.return_value
            .execute.return_value
        ) = MagicMock(data=None)

        client = _client_with(mock)
        response = client.delete("/api/v1/chat/conversations/unknown")

        assert response.status_code == 404
        assert response.json()["detail"]["code"] == "CONVERSATION_NOT_FOUND"
