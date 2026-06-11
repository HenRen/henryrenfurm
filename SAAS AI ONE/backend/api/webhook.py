import logging
from typing import Annotated, Optional

import stripe
from fastapi import APIRouter, Depends, HTTPException, Request, status
from supabase import Client

from core.config import Settings, get_settings
from core.database import get_supabase

router = APIRouter()
logger = logging.getLogger(__name__)

# Maps Stripe subscription statuses to our internal stripe_status values
_STRIPE_STATUS_MAP = {
    "active": "active",
    "trialing": "trialing",
    "past_due": "past_due",
    "canceled": "canceled",
    "incomplete": "incomplete",
    "incomplete_expired": "canceled",
    "unpaid": "past_due",
    "paused": "inactive",
}


@router.post("/billing/webhook")
async def stripe_webhook(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    supabase: Annotated[Client, Depends(get_supabase)],
) -> dict:
    """
    Receives Stripe webhook events and updates the tenants table.
    Authentication: Stripe-Signature header (HMAC-SHA256).
    No JWT required — this endpoint is called by Stripe, not the frontend.

    Configure in Stripe dashboard:
      Endpoint URL: https://your-domain.com/api/v1/billing/webhook
      Events to send: checkout.session.completed,
                      customer.subscription.updated,
                      customer.subscription.created,
                      customer.subscription.deleted,
                      invoice.payment_failed
    """
    payload = await request.body()
    sig_header = request.headers.get("stripe-signature", "")

    # ── Signature verification ────────────────────────────────────
    if not settings.stripe_webhook_secret:
        # Dev mode: skip verification if secret is not configured
        logger.warning("STRIPE_WEBHOOK_SECRET not set — skipping signature check")
        try:
            import json
            event = json.loads(payload)
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error": "Ongeldig payload", "code": "INVALID_PAYLOAD"},
            ) from exc
    else:
        try:
            event = stripe.WebhookSignature.verify_header(
                payload,
                sig_header,
                settings.stripe_webhook_secret,
                tolerance=300,
            )
        except stripe.SignatureVerificationError as exc:
            logger.warning("Stripe webhook signature verification failed: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "error": "Ongeldige webhook handtekening",
                    "code": "INVALID_SIGNATURE",
                },
            ) from exc

    event_type: str = event.get("type", "")
    data_object: dict = event.get("data", {}).get("object", {})

    logger.info("Stripe webhook received: %s", event_type)

    # ── Event routing ─────────────────────────────────────────────
    try:
        if event_type == "checkout.session.completed":
            _handle_checkout_completed(data_object, supabase)

        elif event_type in (
            "customer.subscription.created",
            "customer.subscription.updated",
        ):
            _handle_subscription_updated(data_object, supabase)

        elif event_type == "customer.subscription.deleted":
            _handle_subscription_deleted(data_object, supabase)

        elif event_type == "invoice.payment_failed":
            _handle_payment_failed(data_object, supabase)

        else:
            # Acknowledge unhandled events without error — idempotent
            logger.debug("Unhandled Stripe event type: %s", event_type)

    except Exception as exc:
        # Log but don't return 5xx — Stripe would retry indefinitely
        logger.error("Error processing webhook %s: %s", event_type, exc)

    return {"data": {"received": True}, "meta": {"count": 1}}


# ── Event handlers ────────────────────────────────────────────────────────────

def _find_tenant_id(data_object: dict, supabase: Client) -> Optional[str]:
    """
    Resolves a tenant_id from a Stripe event object.
    Priority: 1) metadata.tenant_id, 2) stripe_customer_id lookup.
    """
    # 1. Prefer the tenant_id we embedded in checkout metadata (WBS 0.4.1)
    tenant_id = (data_object.get("metadata") or {}).get("tenant_id")
    if tenant_id:
        return tenant_id

    # 2. Fallback: look up tenant by stripe_customer_id
    customer_id = data_object.get("customer")
    if not customer_id:
        return None

    result = (
        supabase.table("tenants")
        .select("id")
        .eq("stripe_customer_id", customer_id)
        .maybeSingle()
        .execute()
    )
    if result.data:
        return result.data["id"]

    return None


def _update_tenant(supabase: Client, tenant_id: str, patch: dict) -> None:
    """Applies a patch dict to the tenants row identified by tenant_id."""
    supabase.table("tenants").update(patch).eq("id", tenant_id).execute()


def _handle_checkout_completed(data_object: dict, supabase: Client) -> None:
    """
    checkout.session.completed — subscription was created via Checkout.
    Persists the subscription ID so future subscription events can be
    correlated back to the tenant.
    """
    tenant_id = _find_tenant_id(data_object, supabase)
    if not tenant_id:
        logger.warning("checkout.session.completed: could not resolve tenant_id")
        return

    subscription_id = data_object.get("subscription")
    if subscription_id:
        _update_tenant(
            supabase,
            tenant_id,
            {"stripe_subscription_id": subscription_id},
        )
        logger.info(
            "Tenant %s: stripe_subscription_id set to %s",
            tenant_id,
            subscription_id,
        )


def _handle_subscription_updated(data_object: dict, supabase: Client) -> None:
    """
    customer.subscription.created / .updated — sync stripe_status.
    This is the primary event that activates a tenant's account.
    """
    tenant_id = _find_tenant_id(data_object, supabase)
    if not tenant_id:
        logger.warning(
            "customer.subscription.updated: could not resolve tenant_id "
            "for subscription %s",
            data_object.get("id"),
        )
        return

    raw_status: str = data_object.get("status", "")
    mapped_status = _STRIPE_STATUS_MAP.get(raw_status, "inactive")

    _update_tenant(supabase, tenant_id, {"stripe_status": mapped_status})
    logger.info(
        "Tenant %s: stripe_status updated to %s (from Stripe '%s')",
        tenant_id,
        mapped_status,
        raw_status,
    )


def _handle_subscription_deleted(data_object: dict, supabase: Client) -> None:
    """customer.subscription.deleted — subscription was fully cancelled."""
    tenant_id = _find_tenant_id(data_object, supabase)
    if not tenant_id:
        return

    _update_tenant(supabase, tenant_id, {"stripe_status": "canceled"})
    logger.info("Tenant %s: stripe_status set to canceled (subscription deleted)", tenant_id)


def _handle_payment_failed(data_object: dict, supabase: Client) -> None:
    """
    invoice.payment_failed — payment could not be collected.
    The invoice object has a subscription field, not a tenant_id in metadata,
    so we fall back to customer lookup.
    """
    tenant_id = _find_tenant_id(data_object, supabase)
    if not tenant_id:
        return

    _update_tenant(supabase, tenant_id, {"stripe_status": "past_due"})
    logger.info("Tenant %s: stripe_status set to past_due (payment failed)", tenant_id)
