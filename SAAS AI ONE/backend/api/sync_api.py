# WBS 1A.7.1–1A.7.2 — Sync trigger endpoints (aangeroepen door n8n workflows)
from datetime import datetime, timezone
from typing import Annotated, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from supabase import Client

from core.config import Settings, get_settings
from core.database import get_supabase
from core.tenant import CurrentTenant
from ollama.client import OllamaClient
from sync.engine import run_full_sync, run_delta_sync, SyncResult
from sync.rate_limiter import RateLimiter

router = APIRouter()


def _get_ollama(settings: Settings) -> OllamaClient:
    return OllamaClient(base_url=settings.ollama_base_url)


# ── Sync trigger (WBS 1A.7.1 — handmatig / n8n cron) ─────────────

@router.post("/sync/trigger")
async def trigger_sync(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
    settings: Annotated[Settings, Depends(get_settings)],
    source_system: Optional[str] = None,
) -> dict:
    """Trigger a full sync for the current tenant.

    Called by n8n daily cron workflow (02:00) or manually from the dashboard.
    Optionally restrict to one source_system.
    """
    ollama = _get_ollama(settings)
    rate_limiter = RateLimiter(supabase)

    results: List[SyncResult] = await run_full_sync(
        tenant_id=ctx.tenant_id,
        supabase=supabase,
        ollama=ollama,
        source_system=source_system,
        rate_limiter=rate_limiter,
    )

    return {
        "syncs": len(results),
        "resultaten": [
            {
                "source_system": r.source_system,
                "status": r.status,
                "records_verwerkt": r.records_verwerkt,
                "records_nieuw": r.records_nieuw,
                "fouten": r.fouten,
            }
            for r in results
        ],
    }


# ── Webhook delta-sync (WBS 1A.7.2 — n8n webhook workflow) ────────

class WebhookPayload(BaseModel):
    tenant_id: str
    source_system: str
    since: Optional[str] = None   # ISO-8601 timestamp; defaults to 1 hour ago


@router.post("/sync/webhook")
async def webhook_delta_sync(
    payload: WebhookPayload,
    supabase: Annotated[Client, Depends(get_supabase)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> dict:
    """Delta-sync triggered by a webhook from Exact Online or AFAS.

    This endpoint is called by n8n when a source system pushes a change
    notification. It does NOT require user JWT auth — the tenant_id in
    the payload is validated against the DB.

    Production: protect this endpoint with a shared webhook secret header
    (add SYNC_WEBHOOK_SECRET to settings and validate here).
    """
    since_dt: datetime
    if payload.since:
        try:
            since_dt = datetime.fromisoformat(payload.since.replace("Z", "+00:00"))
        except ValueError:
            raise HTTPException(status_code=422, detail="Ongeldig 'since' formaat (verwacht ISO-8601)")
    else:
        from datetime import timedelta
        since_dt = datetime.now(timezone.utc) - timedelta(hours=1)

    ollama = _get_ollama(settings)
    rate_limiter = RateLimiter(supabase)

    result = await run_delta_sync(
        tenant_id=payload.tenant_id,
        source_system=payload.source_system,
        since=since_dt,
        supabase=supabase,
        ollama=ollama,
        rate_limiter=rate_limiter,
    )

    return {
        "status": result.status,
        "records_verwerkt": result.records_verwerkt,
        "fouten": result.fouten,
    }


# ── Sync-runs overzicht (WBS 1A.8.3) ─────────────────────────────

@router.get("/sync/runs")
async def list_sync_runs(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
    bron: Optional[str] = None,
    limit: int = 20,
) -> dict:
    """Return recent sync runs for the dashboard sync-overview."""
    query = (
        supabase.table("klant_sync_runs")
        .select("*")
        .eq("tenant_id", ctx.tenant_id)
        .order("gestart_op", desc=True)
        .limit(limit)
    )
    if bron:
        query = query.eq("bron_systeem", bron)

    result = query.execute()
    return {"runs": result.data or []}
