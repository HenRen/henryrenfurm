"""
Tests for the get_current_tenant dependency (WBS 0.2.2).

Uses FastAPI dependency overrides to mock:
- get_current_user  → returns a controlled TokenPayload
- get_supabase      → returns a fake Supabase client

Run with: pytest tests/test_tenant.py -v
"""

from typing import Optional
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.auth import TokenPayload, get_current_user
from core.database import get_supabase
from core.tenant import CurrentTenant, TenantContext, get_current_tenant


# ── Helpers ────────────────────────────────────────────────────────────────────

def make_supabase_mock(
    profile_data: Optional[dict],
    tenant_data: Optional[dict],
) -> MagicMock:
    """
    Returns a mock Supabase client that mimics the chained query API:
    supabase.table(...).select(...).eq(...).single().execute()
    """
    mock = MagicMock()

    profile_execute = MagicMock()
    profile_execute.data = profile_data

    tenant_execute = MagicMock()
    tenant_execute.data = tenant_data

    # First call to .table() → profile chain; second call → tenant chain
    profile_chain = MagicMock()
    profile_chain.select.return_value.eq.return_value.single.return_value.execute.return_value = profile_execute

    tenant_chain = MagicMock()
    tenant_chain.select.return_value.eq.return_value.single.return_value.execute.return_value = tenant_execute

    mock.table.side_effect = [profile_chain, tenant_chain]
    return mock


def make_app_with_overrides(
    user: TokenPayload,
    supabase_mock: MagicMock,
) -> TestClient:
    """Creates a minimal FastAPI app with a protected test endpoint."""
    app = FastAPI()

    @app.get("/test-tenant")
    def _route(ctx: CurrentTenant) -> dict:
        return {
            "data": {
                "tenant_id": ctx.tenant_id,
                "role": ctx.role,
                "stripe_status": ctx.stripe_status,
            }
        }

    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_supabase] = lambda: supabase_mock

    return TestClient(app)


# ── Tests ──────────────────────────────────────────────────────────────────────

USER = TokenPayload(sub="user-uuid-123", email="test@acme.nl")

PROFILE = {"tenant_id": "tenant-uuid-456", "role": "owner"}
TENANT_ACTIVE = {"id": "tenant-uuid-456", "slug": "acme-bv", "stripe_status": "active"}
TENANT_TRIALING = {"id": "tenant-uuid-456", "slug": "acme-bv", "stripe_status": "trialing"}
TENANT_CANCELED = {"id": "tenant-uuid-456", "slug": "acme-bv", "stripe_status": "canceled"}
TENANT_PAST_DUE = {"id": "tenant-uuid-456", "slug": "acme-bv", "stripe_status": "past_due"}


def test_active_tenant_returns_context():
    client = make_app_with_overrides(USER, make_supabase_mock(PROFILE, TENANT_ACTIVE))
    response = client.get("/test-tenant")
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["tenant_id"] == "tenant-uuid-456"
    assert data["role"] == "owner"
    assert data["stripe_status"] == "active"


def test_trialing_tenant_is_allowed():
    client = make_app_with_overrides(USER, make_supabase_mock(PROFILE, TENANT_TRIALING))
    response = client.get("/test-tenant")
    assert response.status_code == 200
    assert response.json()["data"]["stripe_status"] == "trialing"


def test_canceled_tenant_returns_403():
    client = make_app_with_overrides(USER, make_supabase_mock(PROFILE, TENANT_CANCELED))
    response = client.get("/test-tenant")
    assert response.status_code == 403
    body = response.json()
    assert body["detail"]["code"] == "SUBSCRIPTION_INACTIVE"
    assert body["detail"]["details"]["stripe_status"] == "canceled"


def test_past_due_tenant_returns_403():
    client = make_app_with_overrides(USER, make_supabase_mock(PROFILE, TENANT_PAST_DUE))
    response = client.get("/test-tenant")
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "SUBSCRIPTION_INACTIVE"


def test_missing_profile_returns_401():
    client = make_app_with_overrides(USER, make_supabase_mock(None, TENANT_ACTIVE))
    response = client.get("/test-tenant")
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "PROFILE_NOT_FOUND"


def test_missing_tenant_returns_401():
    client = make_app_with_overrides(USER, make_supabase_mock(PROFILE, None))
    response = client.get("/test-tenant")
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "TENANT_NOT_FOUND"


def test_tenant_id_not_from_request_body():
    """
    Verifies the tenant_id in TenantContext always comes from the DB,
    not from any user-controlled input.
    """
    client = make_app_with_overrides(USER, make_supabase_mock(PROFILE, TENANT_ACTIVE))
    # Even if the request contains a different tenant_id, the response
    # must reflect what's in the database, not the request.
    response = client.get("/test-tenant", params={"tenant_id": "EVIL-TENANT"})
    assert response.status_code == 200
    assert response.json()["data"]["tenant_id"] == "tenant-uuid-456"
