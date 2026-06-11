"""
Smoke tests for POST /api/v1/billing/checkout (WBS 0.4.1).
Stripe and Supabase are fully mocked — no external calls.

Run with: pytest tests/test_billing.py -v
"""

from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from core.auth import TokenPayload, get_current_user
from core.database import get_supabase
from core.tenant import CurrentTenant, TenantContext, get_current_tenant
from main import app

# ── Shared fixtures ────────────────────────────────────────────────────────────

TENANT_CTX = TenantContext(
    user_id="user-uuid-1",
    email="test@acme.nl",
    tenant_id="tenant-uuid-1",
    tenant_slug="acme-bv",
    stripe_status="trialing",
    role="owner",
)

PRICE_ID = "price_starter_123"


def make_supabase_mock(existing_customer_id: str = "") -> MagicMock:
    mock = MagicMock()
    tenant_data = {
        "id": "tenant-uuid-1",
        "stripe_customer_id": existing_customer_id or None,
    }
    (
        mock.table.return_value
        .select.return_value
        .eq.return_value
        .single.return_value
        .execute.return_value
    ).data = tenant_data
    # update chain (for persisting customer_id)
    (
        mock.table.return_value
        .update.return_value
        .eq.return_value
        .execute.return_value
    ).data = [tenant_data]
    return mock


def make_client(
    supabase_mock: MagicMock,
    stripe_secret: str = "sk_test_fake",
    starter_price: str = PRICE_ID,
) -> TestClient:
    from core.config import Settings

    test_settings = Settings(
        supabase_url="https://x.supabase.co",
        supabase_service_role_key="x",
        jwt_secret="x",
        stripe_secret_key=stripe_secret,
        stripe_price_id_starter=starter_price,
        stripe_price_id_pro="price_pro_456",
        next_public_app_url="http://localhost:3000",
    )

    app.dependency_overrides[get_current_user] = lambda: TokenPayload(
        sub="user-uuid-1", email="test@acme.nl"
    )
    app.dependency_overrides[get_current_tenant] = lambda: TENANT_CTX
    app.dependency_overrides[get_supabase] = lambda: supabase_mock

    from core.config import get_settings
    app.dependency_overrides[get_settings] = lambda: test_settings

    return TestClient(app)


# ── Tests ──────────────────────────────────────────────────────────────────────

def test_checkout_returns_url_for_new_customer():
    supabase_mock = make_supabase_mock(existing_customer_id="")

    fake_customer = MagicMock()
    fake_customer.id = "cus_new_123"

    fake_session = MagicMock()
    fake_session.url = "https://checkout.stripe.com/pay/cs_test_abc"

    with patch("api.billing._get_stripe_client") as mock_stripe_factory:
        stripe_client = MagicMock()
        stripe_client.customers.create.return_value = fake_customer
        stripe_client.checkout.sessions.create.return_value = fake_session
        mock_stripe_factory.return_value = stripe_client

        client = make_client(supabase_mock)
        response = client.post(
            "/api/v1/billing/checkout", json={"price_id": PRICE_ID}
        )

    assert response.status_code == 200
    body = response.json()
    assert body["data"]["checkout_url"] == "https://checkout.stripe.com/pay/cs_test_abc"
    assert body["meta"]["count"] == 1


def test_checkout_reuses_existing_customer():
    supabase_mock = make_supabase_mock(existing_customer_id="cus_existing_999")

    fake_session = MagicMock()
    fake_session.url = "https://checkout.stripe.com/pay/cs_test_xyz"

    with patch("api.billing._get_stripe_client") as mock_stripe_factory:
        stripe_client = MagicMock()
        stripe_client.checkout.sessions.create.return_value = fake_session
        mock_stripe_factory.return_value = stripe_client

        client = make_client(supabase_mock)
        response = client.post(
            "/api/v1/billing/checkout", json={"price_id": PRICE_ID}
        )

    assert response.status_code == 200
    # Customer create must NOT have been called
    stripe_client.customers.create.assert_not_called()
    # Session must use the existing customer_id
    call_params = stripe_client.checkout.sessions.create.call_args[1]["params"]
    assert call_params["customer"] == "cus_existing_999"


def test_checkout_invalid_price_id_returns_400():
    client = make_client(make_supabase_mock())
    response = client.post(
        "/api/v1/billing/checkout", json={"price_id": "price_evil_hack"}
    )
    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "INVALID_PRICE_ID"


def test_checkout_stripe_not_configured_returns_503():
    client = make_client(make_supabase_mock(), stripe_secret="")
    response = client.post(
        "/api/v1/billing/checkout", json={"price_id": PRICE_ID}
    )
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "STRIPE_NOT_CONFIGURED"


def test_checkout_missing_body_returns_422():
    client = make_client(make_supabase_mock())
    response = client.post("/api/v1/billing/checkout", json={})
    assert response.status_code == 422


def teardown_module():
    app.dependency_overrides.clear()
