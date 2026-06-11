from typing import Annotated, Optional

import stripe
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from supabase import Client

from core.config import Settings, get_settings
from core.database import get_supabase
from core.tenant import CurrentTenant, TenantContext

router = APIRouter(prefix="/billing")


class CheckoutRequest(BaseModel):
    price_id: str


class CheckoutResponse(BaseModel):
    data: dict
    meta: dict


def _get_stripe_client(settings: Settings) -> stripe.StripeClient:
    return stripe.StripeClient(settings.stripe_secret_key)


@router.post("/checkout", response_model=CheckoutResponse, status_code=200)
def create_checkout_session(
    body: CheckoutRequest,
    ctx: CurrentTenant,
    settings: Annotated[Settings, Depends(get_settings)],
    supabase: Annotated[Client, Depends(get_supabase)],
) -> CheckoutResponse:
    """
    Creates a Stripe Checkout Session for a subscription.

    - Requires a valid JWT (CurrentTenant dependency).
    - Creates a Stripe Customer for the tenant on first call.
    - Persists stripe_customer_id to the tenants table.
    - Returns a checkout_url the client should redirect to.

    The tenant's stripe_status is NOT updated here — that happens
    via the Stripe webhook (WBS 0.4.2) after payment succeeds.
    """
    if not settings.stripe_secret_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "error": "Stripe is niet geconfigureerd",
                "code": "STRIPE_NOT_CONFIGURED",
            },
        )

    # Validate that the price_id is one of the configured plans
    allowed_prices = {
        settings.stripe_price_id_starter,
        settings.stripe_price_id_pro,
    } - {""}  # remove empty strings (unconfigured)

    if allowed_prices and body.price_id not in allowed_prices:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "Ongeldig abonnement geselecteerd",
                "code": "INVALID_PRICE_ID",
            },
        )

    stripe_client = _get_stripe_client(settings)
    customer_id: Optional[str] = _resolve_customer(
        ctx, settings, supabase, stripe_client
    )

    success_url = (
        f"{settings.next_public_app_url}"
        "/dashboard/billing/success?session_id={CHECKOUT_SESSION_ID}"
    )
    cancel_url = f"{settings.next_public_app_url}/dashboard/billing/cancel"

    try:
        session = stripe_client.checkout.sessions.create(
            params={
                "mode": "subscription",
                "payment_method_types": ["card"],
                "customer": customer_id,
                "line_items": [{"price": body.price_id, "quantity": 1}],
                "success_url": success_url,
                "cancel_url": cancel_url,
                "metadata": {
                    "tenant_id": ctx.tenant_id,
                    "tenant_slug": ctx.tenant_slug,
                },
                "subscription_data": {
                    "metadata": {"tenant_id": ctx.tenant_id},
                },
            }
        )
    except stripe.StripeError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={
                "error": "Stripe checkout kon niet worden aangemaakt",
                "code": "STRIPE_ERROR",
                "details": {"message": str(exc.user_message or exc)},
            },
        ) from exc

    return CheckoutResponse(
        data={"checkout_url": session.url},
        meta={"count": 1},
    )


def _resolve_customer(
    ctx: TenantContext,
    settings: Settings,
    supabase: Client,
    stripe_client: stripe.StripeClient,
) -> Optional[str]:
    """
    Returns the existing Stripe customer ID for this tenant,
    or creates a new customer and persists it to the database.
    """
    # Fetch current customer_id from tenants table
    result = supabase.table("tenants").select("*").eq("id", ctx.tenant_id).single().execute()
    tenant_data = result.data

    if tenant_data and tenant_data.get("stripe_customer_id"):
        return tenant_data["stripe_customer_id"]

    # Create new Stripe customer
    try:
        customer = stripe_client.customers.create(
            params={
                "email": ctx.email,
                "metadata": {
                    "tenant_id": ctx.tenant_id,
                    "tenant_slug": ctx.tenant_slug,
                },
            }
        )
    except stripe.StripeError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={
                "error": "Stripe klant kon niet worden aangemaakt",
                "code": "STRIPE_CUSTOMER_ERROR",
            },
        ) from exc

    # Persist customer_id — best-effort (don't fail checkout if this fails)
    supabase.table("tenants").update(
        {"stripe_customer_id": customer.id}
    ).eq("id", ctx.tenant_id).execute()

    return customer.id
