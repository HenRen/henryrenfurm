"""
Tests for WBS 0.4.2 — Stripe webhook endpoint.

The webhook authenticates via Stripe-Signature (HMAC-SHA256), not JWT.
We mock stripe.WebhookSignature.verify_header so tests don't need real secrets.
"""
import json
from typing import Optional
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from core.config import Settings, get_settings
from core.database import get_supabase
from main import app

# ── Shared fixtures ────────────────────────────────────────────────────────────

TENANT_ID = "tenant-uuid-0001"
CUSTOMER_ID = "cus_test123"
SUBSCRIPTION_ID = "sub_test456"

BASE_SETTINGS = Settings(
    supabase_url="https://example.supabase.co",
    supabase_service_role_key="service-key",
    jwt_secret="test-secret",
    stripe_secret_key="sk_test_xxx",
    stripe_webhook_secret="whsec_test",
)

# Settings without webhook secret — skips signature verification in dev mode
DEV_SETTINGS = Settings(
    supabase_url="https://example.supabase.co",
    supabase_service_role_key="service-key",
    jwt_secret="test-secret",
    stripe_secret_key="sk_test_xxx",
    stripe_webhook_secret="",
)


def _make_supabase_mock() -> MagicMock:
    """Returns a Supabase client mock whose table().update/select chains succeed."""
    mock = MagicMock()
    # Fluent chain: .table().update().eq().execute()
    (
        mock.table.return_value
        .update.return_value
        .eq.return_value
        .execute.return_value
    ) = MagicMock(data=None)
    # Fluent chain: .table().select().eq().maybeSingle().execute()
    (
        mock.table.return_value
        .select.return_value
        .eq.return_value
        .maybeSingle.return_value
        .execute.return_value
    ) = MagicMock(data=None)
    return mock


def _build_event(event_type: str, obj: dict) -> dict:
    return {
        "id": "evt_test",
        "type": event_type,
        "data": {"object": obj},
    }


def _client_with(settings: Settings, supabase: MagicMock) -> TestClient:
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_supabase] = lambda: supabase
    client = TestClient(app, raise_server_exceptions=False)
    return client


# ── Tests ──────────────────────────────────────────────────────────────────────

class TestWebhookSignature:
    def test_invalid_signature_returns_400(self) -> None:
        """A bad Stripe-Signature header must return 400 INVALID_SIGNATURE."""
        import stripe

        supabase = _make_supabase_mock()
        client = _client_with(BASE_SETTINGS, supabase)

        with patch.object(
            stripe.WebhookSignature,
            "verify_header",
            side_effect=stripe.SignatureVerificationError("bad sig", sig_header=""),
        ):
            response = client.post(
                "/api/v1/billing/webhook",
                content=b'{"type":"test"}',
                headers={"stripe-signature": "bad"},
            )

        assert response.status_code == 400
        body = response.json()
        assert body["detail"]["code"] == "INVALID_SIGNATURE"

    def test_dev_mode_skips_signature_check(self) -> None:
        """When STRIPE_WEBHOOK_SECRET is empty, signature verification is skipped."""
        supabase = _make_supabase_mock()
        client = _client_with(DEV_SETTINGS, supabase)

        payload = json.dumps(
            _build_event("checkout.session.completed", {
                "metadata": {"tenant_id": TENANT_ID},
                "subscription": SUBSCRIPTION_ID,
            })
        ).encode()

        response = client.post(
            "/api/v1/billing/webhook",
            content=payload,
            headers={"content-type": "application/json"},
        )

        assert response.status_code == 200
        assert response.json()["data"]["received"] is True


class TestCheckoutCompleted:
    def test_persists_subscription_id(self) -> None:
        """checkout.session.completed must save the subscription_id."""
        import stripe

        supabase = _make_supabase_mock()
        client = _client_with(BASE_SETTINGS, supabase)

        event_obj = {
            "metadata": {"tenant_id": TENANT_ID},
            "subscription": SUBSCRIPTION_ID,
            "customer": CUSTOMER_ID,
        }
        payload = json.dumps(_build_event("checkout.session.completed", event_obj)).encode()

        with patch.object(
            stripe.WebhookSignature,
            "verify_header",
            return_value=_build_event("checkout.session.completed", event_obj),
        ):
            response = client.post(
                "/api/v1/billing/webhook",
                content=payload,
                headers={"stripe-signature": "t=1,v1=sig"},
            )

        assert response.status_code == 200
        # Verify update was called with subscription ID
        supabase.table.assert_called_with("tenants")
        update_call = supabase.table.return_value.update
        update_call.assert_called_with({"stripe_subscription_id": SUBSCRIPTION_ID})

    def test_no_tenant_id_in_metadata_falls_back_to_customer_lookup(self) -> None:
        """If metadata.tenant_id is absent, it falls back to customer lookup."""
        import stripe

        supabase = _make_supabase_mock()
        # Stub the customer lookup to return a tenant
        (
            supabase.table.return_value
            .select.return_value
            .eq.return_value
            .maybeSingle.return_value
            .execute.return_value
        ) = MagicMock(data={"id": TENANT_ID})

        client = _client_with(BASE_SETTINGS, supabase)

        event_obj = {
            "metadata": {},
            "subscription": SUBSCRIPTION_ID,
            "customer": CUSTOMER_ID,
        }
        payload = json.dumps(_build_event("checkout.session.completed", event_obj)).encode()

        with patch.object(
            stripe.WebhookSignature,
            "verify_header",
            return_value=_build_event("checkout.session.completed", event_obj),
        ):
            response = client.post(
                "/api/v1/billing/webhook",
                content=payload,
                headers={"stripe-signature": "t=1,v1=sig"},
            )

        assert response.status_code == 200
        # Customer lookup must have been attempted
        supabase.table.return_value.select.assert_called()


class TestSubscriptionUpdated:
    def test_sets_stripe_status_active(self) -> None:
        """customer.subscription.updated with status=active sets stripe_status=active."""
        import stripe

        supabase = _make_supabase_mock()
        client = _client_with(BASE_SETTINGS, supabase)

        event_obj = {
            "id": SUBSCRIPTION_ID,
            "status": "active",
            "customer": CUSTOMER_ID,
            "metadata": {"tenant_id": TENANT_ID},
        }
        payload = json.dumps(_build_event("customer.subscription.updated", event_obj)).encode()

        with patch.object(
            stripe.WebhookSignature,
            "verify_header",
            return_value=_build_event("customer.subscription.updated", event_obj),
        ):
            response = client.post(
                "/api/v1/billing/webhook",
                content=payload,
                headers={"stripe-signature": "t=1,v1=sig"},
            )

        assert response.status_code == 200
        supabase.table.return_value.update.assert_called_with({"stripe_status": "active"})

    def test_maps_incomplete_expired_to_canceled(self) -> None:
        """Stripe's 'incomplete_expired' must map to our 'canceled' status."""
        import stripe

        supabase = _make_supabase_mock()
        client = _client_with(BASE_SETTINGS, supabase)

        event_obj = {
            "id": SUBSCRIPTION_ID,
            "status": "incomplete_expired",
            "customer": CUSTOMER_ID,
            "metadata": {"tenant_id": TENANT_ID},
        }
        payload = json.dumps(_build_event("customer.subscription.updated", event_obj)).encode()

        with patch.object(
            stripe.WebhookSignature,
            "verify_header",
            return_value=_build_event("customer.subscription.updated", event_obj),
        ):
            response = client.post(
                "/api/v1/billing/webhook",
                content=payload,
                headers={"stripe-signature": "t=1,v1=sig"},
            )

        assert response.status_code == 200
        supabase.table.return_value.update.assert_called_with({"stripe_status": "canceled"})


class TestSubscriptionDeleted:
    def test_sets_stripe_status_canceled(self) -> None:
        """customer.subscription.deleted must always set stripe_status=canceled."""
        import stripe

        supabase = _make_supabase_mock()
        client = _client_with(BASE_SETTINGS, supabase)

        event_obj = {
            "id": SUBSCRIPTION_ID,
            "customer": CUSTOMER_ID,
            "metadata": {"tenant_id": TENANT_ID},
        }
        payload = json.dumps(_build_event("customer.subscription.deleted", event_obj)).encode()

        with patch.object(
            stripe.WebhookSignature,
            "verify_header",
            return_value=_build_event("customer.subscription.deleted", event_obj),
        ):
            response = client.post(
                "/api/v1/billing/webhook",
                content=payload,
                headers={"stripe-signature": "t=1,v1=sig"},
            )

        assert response.status_code == 200
        supabase.table.return_value.update.assert_called_with({"stripe_status": "canceled"})


class TestPaymentFailed:
    def test_sets_stripe_status_past_due(self) -> None:
        """invoice.payment_failed must set stripe_status=past_due."""
        import stripe

        supabase = _make_supabase_mock()
        # invoice object typically has customer but no metadata.tenant_id,
        # so fall back to customer lookup
        (
            supabase.table.return_value
            .select.return_value
            .eq.return_value
            .maybeSingle.return_value
            .execute.return_value
        ) = MagicMock(data={"id": TENANT_ID})

        client = _client_with(BASE_SETTINGS, supabase)

        event_obj = {
            "id": "in_test",
            "customer": CUSTOMER_ID,
            "metadata": {},
        }
        payload = json.dumps(_build_event("invoice.payment_failed", event_obj)).encode()

        with patch.object(
            stripe.WebhookSignature,
            "verify_header",
            return_value=_build_event("invoice.payment_failed", event_obj),
        ):
            response = client.post(
                "/api/v1/billing/webhook",
                content=payload,
                headers={"stripe-signature": "t=1,v1=sig"},
            )

        assert response.status_code == 200
        supabase.table.return_value.update.assert_called_with({"stripe_status": "past_due"})


class TestUnhandledEvent:
    def test_unknown_event_returns_200(self) -> None:
        """Unknown event types should be acknowledged with 200 (idempotent)."""
        import stripe

        supabase = _make_supabase_mock()
        client = _client_with(BASE_SETTINGS, supabase)

        event_obj: dict = {}
        payload = json.dumps(_build_event("product.created", event_obj)).encode()

        with patch.object(
            stripe.WebhookSignature,
            "verify_header",
            return_value=_build_event("product.created", event_obj),
        ):
            response = client.post(
                "/api/v1/billing/webhook",
                content=payload,
                headers={"stripe-signature": "t=1,v1=sig"},
            )

        assert response.status_code == 200
        assert response.json()["data"]["received"] is True
        # No DB calls for unhandled events
        supabase.table.return_value.update.assert_not_called()
