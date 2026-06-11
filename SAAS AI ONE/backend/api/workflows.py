# WBS 3.1.4 + 3.3.1 + 3.3.2 + 3.3.3 + 3.3.4 + 3.4.3
# Module 3 — AI Procesautomatisering: workflow management API
"""
Routes:
  GET  /api/v1/workflows                       — 3.3.1 overzicht actieve workflows
  GET  /api/v1/workflows/templates             — 3.1.4 template-gallerij
  POST /api/v1/workflows/templates/{id}/activate — 3.3.3 één-klik activatie
  GET  /api/v1/workflows/{id}/runs             — 3.3.2 laatste 50 runs
  POST /api/v1/workflows/{id}/toggle           — activeer/deactiveer
  DELETE /api/v1/workflows/{id}               — verwijder
  GET  /api/v1/workflows/usage                 — 3.4.3 run-gebruik vs limiet
  POST /api/v1/workflows/webhook/error         — 3.3.4 fout-notificatie ontvangen
"""
import logging
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from supabase import Client

from core.config import get_settings
from core.database import get_supabase
from core.tenant import CurrentTenant
from n8n.client import N8nClient, N8nApiError, make_n8n_client
from n8n.templates import get_registry, check_run_limit, get_run_limit

router = APIRouter(prefix="/workflows")
logger = logging.getLogger(__name__)


# ── Dependency: n8n client ────────────────────────────────────────────────────

async def get_n8n_client(
    ctx: CurrentTenant,
    settings=Depends(get_settings),
) -> N8nClient:
    return make_n8n_client(ctx.tenant_slug, settings)


N8nDep = Annotated[N8nClient, Depends(get_n8n_client)]


def _require_editor(ctx: CurrentTenant) -> None:
    if ctx.role not in ("admin", "owner", "editor"):
        raise HTTPException(status_code=403, detail={"error": "Editor-toegang vereist", "code": "EDITOR_REQUIRED"})


def _require_admin(ctx: CurrentTenant) -> None:
    if ctx.role not in ("admin", "owner"):
        raise HTTPException(status_code=403, detail={"error": "Admin-toegang vereist", "code": "ADMIN_REQUIRED"})


# ── Pydantic schemas ──────────────────────────────────────────────────────────

class ActivateTemplateRequest(BaseModel):
    name: Optional[str] = None           # optionele override van workflow-naam
    credentials: Optional[dict] = None   # credential-overrides per node


class ErrorNotificationRequest(BaseModel):
    workflow_id: str
    workflow_name: str
    error_message: str
    execution_id: Optional[str] = None


# ══════════════════════════════════════════════════════════════════════════════
# 3.3.1 — Workflow-overzicht
# ══════════════════════════════════════════════════════════════════════════════

@router.get("")
async def list_workflows(
    ctx: CurrentTenant,
    n8n: N8nDep,
    active_only: bool = Query(default=False),
) -> dict:
    """Overzicht van alle (of alleen actieve) workflows voor deze tenant."""
    _require_editor(ctx)
    try:
        workflows = await n8n.list_workflows(active_only=active_only)
        # Filter op tenant-tag
        tenant_tag = f"tenant:{ctx.tenant_slug}"
        own = [
            w for w in workflows
            if any(t.get("name") == tenant_tag for t in (w.get("tags") or []))
        ]
        return {"workflows": own, "count": len(own)}
    except N8nApiError as exc:
        raise HTTPException(status_code=502, detail={"error": f"n8n niet bereikbaar: {exc}", "code": "N8N_UNAVAILABLE"})


# ══════════════════════════════════════════════════════════════════════════════
# 3.1.4 — Template gallerij
# ══════════════════════════════════════════════════════════════════════════════

@router.get("/templates")
def list_templates(ctx: CurrentTenant) -> dict:
    """Template-gallerij: alle beschikbare workflow-templates per categorie."""
    registry = get_registry()
    by_cat = registry.by_category()
    result = []
    for category, templates in sorted(by_cat.items()):
        result.append({
            "category": category,
            "label": registry.category_label(category),
            "templates": [
                {
                    "template_id": t.template_id,
                    "name": t.name,
                    "description": t.description,
                    "wbs": t.wbs,
                }
                for t in templates
            ],
        })
    return {"categories": result, "total": sum(len(c["templates"]) for c in result)}


# ══════════════════════════════════════════════════════════════════════════════
# 3.3.3 — Één-klik template activatie
# ══════════════════════════════════════════════════════════════════════════════

@router.post("/templates/{template_id}/activate", status_code=201)
async def activate_template(
    template_id: str,
    body: ActivateTemplateRequest,
    ctx: CurrentTenant,
    n8n: N8nDep,
    supabase: Annotated[Client, Depends(get_supabase)],
) -> dict:
    """
    Importeert een template als nieuwe workflow in n8n.
    Voegt tenant-tag toe. Controleert run-limiet (3.4.3).
    """
    _require_editor(ctx)

    # 3.4.3 — Run-limiet controle
    usage = await _get_monthly_runs(ctx.tenant_id, supabase)
    if not check_run_limit(usage, ctx.role):
        raise HTTPException(
            status_code=429,
            detail={
                "error": f"Run-limiet bereikt ({get_run_limit(ctx.role)}/maand voor plan '{ctx.role}')",
                "code": "RUN_LIMIT_EXCEEDED",
                "current_runs": usage,
                "limit": get_run_limit(ctx.role),
            },
        )

    registry = get_registry()
    tpl = registry.get(template_id)
    if not tpl:
        raise HTTPException(status_code=404, detail={"error": f"Template '{template_id}' niet gevonden", "code": "TEMPLATE_NOT_FOUND"})

    # Bereid workflow-JSON voor
    wf = dict(tpl.workflow_json)
    if body.name:
        wf["name"] = body.name
    wf.setdefault("tags", [])
    wf["tags"].append({"name": f"tenant:{ctx.tenant_slug}"})

    try:
        created = await n8n.create_workflow(wf)
        return {
            "workflow_id": created.get("id"),
            "name": created.get("name"),
            "active": created.get("active", False),
            "template_id": template_id,
        }
    except N8nApiError as exc:
        raise HTTPException(status_code=502, detail={"error": f"n8n fout: {exc}", "code": "N8N_CREATE_FAILED"})


# ══════════════════════════════════════════════════════════════════════════════
# 3.3.2 — Run-logs (laatste 50 runs per workflow)
# ══════════════════════════════════════════════════════════════════════════════

@router.get("/{workflow_id}/runs")
async def get_workflow_runs(
    workflow_id: str,
    ctx: CurrentTenant,
    n8n: N8nDep,
    limit: int = Query(default=50, ge=1, le=100),
    run_status: Optional[str] = Query(default=None, alias="status"),
) -> dict:
    """Laatste N executions voor een specifieke workflow."""
    _require_editor(ctx)
    try:
        runs = await n8n.list_executions(workflow_id=workflow_id, limit=limit, status=run_status)
        return {"runs": runs, "count": len(runs), "workflow_id": workflow_id}
    except N8nApiError as exc:
        raise HTTPException(status_code=502, detail={"error": str(exc), "code": "N8N_UNAVAILABLE"})


# ══════════════════════════════════════════════════════════════════════════════
# Toggle + Delete
# ══════════════════════════════════════════════════════════════════════════════

@router.post("/{workflow_id}/toggle")
async def toggle_workflow(
    workflow_id: str,
    ctx: CurrentTenant,
    n8n: N8nDep,
) -> dict:
    """Activeer of deactiveer een workflow."""
    _require_editor(ctx)
    try:
        current = await n8n.get_workflow(workflow_id)
        is_active = current.get("active", False)
        if is_active:
            updated = await n8n.deactivate_workflow(workflow_id)
        else:
            updated = await n8n.activate_workflow(workflow_id)
        return {"workflow_id": workflow_id, "active": updated.get("active", not is_active)}
    except N8nApiError as exc:
        raise HTTPException(status_code=502, detail={"error": str(exc), "code": "N8N_UNAVAILABLE"})


@router.delete("/{workflow_id}", status_code=204)
async def delete_workflow(
    workflow_id: str,
    ctx: CurrentTenant,
    n8n: N8nDep,
) -> None:
    """Verwijder een workflow (admin/owner only)."""
    _require_admin(ctx)
    try:
        await n8n.delete_workflow(workflow_id)
    except N8nApiError as exc:
        raise HTTPException(status_code=502, detail={"error": str(exc), "code": "N8N_UNAVAILABLE"})


# ══════════════════════════════════════════════════════════════════════════════
# 3.4.3 — Run-gebruik vs limiet
# ══════════════════════════════════════════════════════════════════════════════

@router.get("/usage")
async def get_usage(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
) -> dict:
    """Huidige maandelijkse workflow-runs vs limiet voor dit plan."""
    runs = await _get_monthly_runs(ctx.tenant_id, supabase)
    limit = get_run_limit(ctx.role)
    return {
        "current_runs": runs,
        "limit": limit,
        "remaining": max(0, limit - runs),
        "pct_used": round(runs / limit * 100, 1) if limit < 999_999 else 0,
        "plan": ctx.role,
        "limit_reached": runs >= limit,
    }


async def _get_monthly_runs(tenant_id: str, supabase) -> int:
    """Telt het aantal workflow-runs in de lopende maand voor deze tenant."""
    try:
        result = (
            supabase.table("workflow_runs")
            .select("id", count="exact")
            .eq("tenant_id", tenant_id)
            .gte("created_at", "date_trunc('month', now())")
            .execute()
        )
        return result.count or 0
    except Exception:
        return 0


# ══════════════════════════════════════════════════════════════════════════════
# 3.3.4 — Fout-notificatie webhook (n8n error trigger → hier)
# ══════════════════════════════════════════════════════════════════════════════

@router.post("/webhook/error")
async def workflow_error_notification(
    body: ErrorNotificationRequest,
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
) -> dict:
    """
    Ontvangt foutmeldingen van n8n Error Trigger node.
    Slaat op in Supabase + stuurt in-app notificatie.
    3.3.4: n8n Error trigger → POST hier → Resend e-mail + Supabase notificatie.
    """
    _require_editor(ctx)

    # Sla fout op in Supabase
    try:
        supabase.table("workflow_errors").insert({
            "tenant_id": ctx.tenant_id,
            "workflow_id": body.workflow_id,
            "workflow_name": body.workflow_name,
            "error_message": body.error_message[:1000],
            "execution_id": body.execution_id,
        }).execute()
    except Exception as exc:
        logger.warning("Workflow fout opslaan mislukt: %s", exc)

    # In-app notificatie via Supabase realtime (fire-and-forget)
    try:
        supabase.table("notifications").insert({
            "tenant_id": ctx.tenant_id,
            "type": "workflow_error",
            "title": f"Workflow mislukt: {body.workflow_name}",
            "message": body.error_message[:200],
            "read": False,
        }).execute()
    except Exception as exc:
        logger.debug("Notificatie aanmaken mislukt: %s", exc)

    return {"status": "ontvangen", "workflow_id": body.workflow_id}
