# WBS 4.4.1 — Plan-limieten voor FB-module
"""
Starter:  max 50 FB-items per maand
Pro:      max 500 FB-items per maand
Business: onbeperkt
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

FB_LIMITS: dict[str, int] = {
    "starter": 50,
    "pro": 500,
    "business": 999_999,
}


def get_fb_limit(plan: str) -> int:
    """Geef de maandelijkse FB-item limiet voor een plan."""
    return FB_LIMITS.get(plan.lower(), FB_LIMITS["starter"])


def check_fb_limit(current_items: int, plan: str) -> bool:
    """
    Controleer of de limiet nog niet bereikt is.

    Returns:
        True als er ruimte is, False als de limiet bereikt/overschreden is.
    """
    return current_items < get_fb_limit(plan)


def current_month() -> str:
    """Geef de huidige maand als 'YYYY-MM' string."""
    return datetime.utcnow().strftime("%Y-%m")


async def get_current_usage(tenant_id: str, supabase: Any) -> int:
    """
    Haal het huidige maandelijkse FB-item gebruik op uit de database.

    Returns:
        Aantal FB-items gegenereerd in de lopende maand.
    """
    maand = current_month()
    result = (
        supabase.table("fb_usage")
        .select("items_count")
        .eq("tenant_id", tenant_id)
        .eq("maand", maand)
        .execute()
    )
    rows = result.data or []
    if not rows:
        return 0
    return rows[0].get("items_count", 0)


async def increment_usage(tenant_id: str, supabase: Any, count: int = 1) -> int:
    """
    Verhoog de gebruiksteller met `count` voor de lopende maand.

    Returns:
        Nieuw totaal voor de lopende maand.
    """
    maand = current_month()
    current = await get_current_usage(tenant_id, supabase)
    new_count = current + count

    supabase.table("fb_usage").upsert({
        "tenant_id": tenant_id,
        "maand": maand,
        "items_count": new_count,
        "updated_at": datetime.utcnow().isoformat(),
    }).execute()

    return new_count
