from typing import Annotated

from fastapi import Depends, HTTPException, status
from pydantic import BaseModel
from supabase import Client

from core.auth import CurrentUser, TokenPayload
from core.database import get_supabase

# Stripe statuses that grant access to the platform
ACTIVE_STATUSES = {"active", "trialing"}


class TenantContext(BaseModel):
    """
    Full context of the authenticated request.
    Injected into every protected endpoint via CurrentTenant.

    tenant_id is authoritative — always sourced from the profiles table,
    never from the request body or JWT custom claims.
    """

    user_id: str        # Supabase auth.users UUID (from JWT sub)
    email: str          # For logging only — never stored in queries
    tenant_id: str      # Foreign key used in every DB query
    tenant_slug: str    # Human-readable identifier for logs
    stripe_status: str  # For feature gating in business logic
    role: str           # owner | admin | member


def get_current_tenant(
    user: CurrentUser,
    supabase: Annotated[Client, Depends(get_supabase)],
) -> TenantContext:
    """
    FastAPI dependency that resolves JWT claims → tenant context.

    Steps:
    1. Look up the profile row for this user (gives tenant_id + role).
    2. Look up the tenant row (gives stripe_status + slug).
    3. Reject tenants with inactive subscriptions with 403.

    Use this on every endpoint that reads or writes business data:
        def my_endpoint(ctx: CurrentTenant) -> dict: ...
    """
    # ── Step 1: profile lookup ────────────────────────────────────
    profile_resp = (
        supabase.table("profiles")
        .select("tenant_id, role")
        .eq("id", user.sub)
        .single()
        .execute()
    )

    if not profile_resp.data:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "error": "Gebruikersprofiel niet gevonden",
                "code": "PROFILE_NOT_FOUND",
            },
        )

    profile = profile_resp.data
    tenant_id: str = profile["tenant_id"]
    role: str = profile["role"]

    # ── Step 2: tenant lookup ─────────────────────────────────────
    tenant_resp = (
        supabase.table("tenants")
        .select("id, slug, stripe_status")
        .eq("id", tenant_id)
        .single()
        .execute()
    )

    if not tenant_resp.data:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "error": "Tenant niet gevonden",
                "code": "TENANT_NOT_FOUND",
            },
        )

    tenant = tenant_resp.data

    # ── Step 3: subscription gate ─────────────────────────────────
    if tenant["stripe_status"] not in ACTIVE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "error": "Abonnement is niet actief",
                "code": "SUBSCRIPTION_INACTIVE",
                "details": {"stripe_status": tenant["stripe_status"]},
            },
        )

    return TenantContext(
        user_id=user.sub,
        email=user.email,
        tenant_id=tenant_id,
        tenant_slug=tenant["slug"],
        stripe_status=tenant["stripe_status"],
        role=role,
    )


# Convenience type alias — use this in every protected endpoint
CurrentTenant = Annotated[TenantContext, Depends(get_current_tenant)]
