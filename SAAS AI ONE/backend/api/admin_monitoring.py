# WBS 1A.12.3 — Admin-dashboard 'Ollama & RAG' API endpoints
"""
Admin-monitoring endpoints — alleen toegankelijk voor platform-admins.

Routes:
  GET /api/v1/admin/ollama/metrics   — laatste N Ollama resource-metingen
  GET /api/v1/admin/rag/metrics      — RAG-kwaliteitsmetrics (per tenant, per periode)
  GET /api/v1/admin/rag/summary      — geaggregeerde kwaliteitsoverzicht
  GET /api/v1/admin/sync/status      — sync-runs overzicht alle tenants (laatste 24u)

Toegangscontrole: role='admin' in TenantContext (platform-admin).
"""
import logging
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from supabase import Client

from core.database import get_supabase
from core.tenant import CurrentTenant

router = APIRouter(prefix="/admin")
logger = logging.getLogger(__name__)

_DEFAULT_LIMIT = 100


def _require_admin(ctx: CurrentTenant) -> CurrentTenant:
    """Controleert of de gebruiker een platform-admin is."""
    if ctx.role not in ("admin", "owner"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error": "Admin-toegang vereist", "code": "ADMIN_REQUIRED"},
        )
    return ctx


# ── Ollama metrics ────────────────────────────────────────────────────────────

@router.get("/ollama/metrics")
def get_ollama_metrics(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
    limit: int = Query(default=60, ge=1, le=1440),  # max 24u bij 1-minuut interval
) -> dict:
    """
    Laatste N Ollama resource-metingen (CPU, RAM, VRAM, status).
    Gesorteerd op collected_at DESC.
    """
    _require_admin(ctx)

    result = (
        supabase.table("ollama_metrics")
        .select("collected_at, cpu_percent, ram_used_gb, ram_percent, vram_used_mb, ollama_ok, active_models")
        .order("collected_at", desc=True)
        .limit(limit)
        .execute()
    )

    return {
        "metrics": result.data or [],
        "count": len(result.data or []),
    }


# ── RAG kwaliteitsmetrics ─────────────────────────────────────────────────────

@router.get("/rag/metrics")
def get_rag_metrics(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
    limit: int = Query(default=_DEFAULT_LIMIT, ge=1, le=1000),
    tenant_filter: Optional[str] = Query(default=None, alias="tenant_id"),
) -> dict:
    """
    RAG-kwaliteitsmetrics per query.
    Optioneel gefilterd op een specifieke tenant.
    """
    _require_admin(ctx)

    query = (
        supabase.table("rag_metrics")
        .select("*")
        .order("created_at", desc=True)
        .limit(limit)
    )
    if tenant_filter:
        query = query.eq("tenant_id", tenant_filter)

    result = query.execute()
    return {
        "metrics": result.data or [],
        "count": len(result.data or []),
    }


@router.get("/rag/summary")
def get_rag_summary(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
) -> dict:
    """
    Geaggregeerd kwaliteitsoverzicht (afgelopen 7 dagen):
    - totaal queries
    - % queries met antwoord
    - gemiddelde latentie
    - gemiddelde similarity score
    - verdeling per provider (ollama vs openai)
    - verdeling per query_mode
    """
    _require_admin(ctx)

    result = (
        supabase.table("rag_metrics")
        .select("latency_ms, answer_found, avg_similarity_score, provider_used, query_mode")
        .gte("created_at", "now() - interval '7 days'")
        .execute()
    )

    rows = result.data or []
    if not rows:
        return {"period": "7d", "total_queries": 0}

    total = len(rows)
    answered = sum(1 for r in rows if r.get("answer_found"))
    avg_latency = sum(r.get("latency_ms", 0) for r in rows) / total
    avg_sim = sum(r.get("avg_similarity_score", 0) for r in rows) / total

    provider_counts: dict = {}
    mode_counts: dict = {}
    for r in rows:
        p = r.get("provider_used", "unknown")
        m = r.get("query_mode", "unknown")
        provider_counts[p] = provider_counts.get(p, 0) + 1
        mode_counts[m] = mode_counts.get(m, 0) + 1

    return {
        "period": "7d",
        "total_queries": total,
        "answer_rate_pct": round(answered / total * 100, 1),
        "avg_latency_ms": round(avg_latency),
        "avg_similarity_score": round(avg_sim, 3),
        "provider_distribution": provider_counts,
        "query_mode_distribution": mode_counts,
    }


# ── Sync-status overzicht ─────────────────────────────────────────────────────

@router.get("/sync/status")
def get_sync_status(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
) -> dict:
    """
    Sync-runs overzicht voor alle tenants (afgelopen 24 uur).
    Geeft totalen per status (voltooid/mislukt/gestart) en per bronsysteem.
    """
    _require_admin(ctx)

    result = (
        supabase.table("klant_sync_runs")
        .select("tenant_id, source_system, status, records_verwerkt, gestart_op, voltooid_op")
        .gte("gestart_op", "now() - interval '24 hours'")
        .order("gestart_op", desc=True)
        .limit(500)
        .execute()
    )

    rows = result.data or []
    status_counts: dict = {}
    for r in rows:
        s = r.get("status", "unknown")
        status_counts[s] = status_counts.get(s, 0) + 1

    return {
        "period": "24h",
        "total_runs": len(rows),
        "by_status": status_counts,
        "runs": rows,
    }
