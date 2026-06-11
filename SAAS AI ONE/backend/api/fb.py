# WBS 4.1.2–4.4.1 — Module 4: AI Functioneel Beheer-as-a-Service — FastAPI Router
"""
Routes:
  POST   /api/v1/fb/user-story          — 4.1.2 User Story genereren
  POST   /api/v1/fb/requirements        — 4.1.3 Requirements analyseren (MoSCoW)
  POST   /api/v1/fb/gherkin             — 4.1.4 Gherkin acceptatiecriteria
  POST   /api/v1/fb/impact              — 4.1.5 Impactanalyse (RAG)
  POST   /api/v1/fb/process             — 4.1.6 Procesbeschrijving (BPMN)
  POST   /api/v1/fb/quality-check       — 4.1.9 Kwaliteitscheck
  GET    /api/v1/fb/projects            — Projectoverzicht
  POST   /api/v1/fb/projects            — Project aanmaken
  GET    /api/v1/fb/projects/{id}       — Project detail
  PATCH  /api/v1/fb/projects/{id}       — Project bijwerken
  GET    /api/v1/fb/items               — FB-items overzicht
  GET    /api/v1/fb/items/{id}          — FB-item detail
  PATCH  /api/v1/fb/items/{id}          — FB-item bijwerken
  DELETE /api/v1/fb/items/{id}          — FB-item verwijderen (admin)
  GET    /api/v1/fb/items/{id}/versions — Versiegeschiedenis
  GET    /api/v1/fb/export              — 4.1.10 Word-export
  GET    /api/v1/fb/templates           — 4.1.7 Template-bibliotheek
  POST   /api/v1/fb/templates           — Template aanmaken
  GET    /api/v1/fb/connectors          — 4.2.10 Connector-overzicht
  POST   /api/v1/fb/connectors          — Connector koppelen
  DELETE /api/v1/fb/connectors/{type}  — Connector verwijderen
  POST   /api/v1/fb/connectors/{type}/test — Connector testen
  POST   /api/v1/fb/items/{id}/push-jira   — 4.2.2 Naar Jira pushen
  POST   /api/v1/fb/items/{id}/push-ado    — 4.2.5 Naar Azure DevOps pushen
  POST   /api/v1/fb/items/{id}/push-confluence — 4.2.8 Naar Confluence pushen
  GET    /api/v1/fb/usage               — 4.4.1 Plan-gebruik
"""

import io
import logging
from datetime import datetime
from typing import Annotated, Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from supabase import Client

from core.database import get_supabase
from core.tenant import CurrentTenant, TenantContext, get_current_tenant
from fb.generators import (
    analyze_impact,
    analyze_requirements,
    generate_gherkin,
    generate_process_description,
    generate_user_story,
    quality_check,
)
from fb.limits import check_fb_limit, get_current_usage, get_fb_limit, increment_usage
from fb.connectors import build_connector, ConnectorError, JiraClient, AzureDevOpsClient, ConfluenceClient

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/fb", tags=["FB — Functioneel Beheer"])


# ── LLM provider dependency (hergebruik van chat module) ───────────────────────

def _get_provider():
    """Lazy import om circulaire imports te voorkomen."""
    from api.chat import get_llm_provider
    return get_llm_provider()


# ── Autorisatie helpers ───────────────────────────────────────────────────────

def _require_editor(ctx: TenantContext) -> None:
    if ctx.role not in ("admin", "owner", "editor"):
        raise HTTPException(status_code=403, detail="Onvoldoende rechten — editor vereist")


def _require_admin(ctx: TenantContext) -> None:
    if ctx.role not in ("admin", "owner"):
        raise HTTPException(status_code=403, detail="Onvoldoende rechten — admin vereist")


def _check_plan_limit(ctx: TenantContext, current: int) -> None:
    plan = ctx.stripe_status if ctx.stripe_status in ("starter", "pro", "business") else "starter"
    if not check_fb_limit(current, plan):
        limit = get_fb_limit(plan)
        raise HTTPException(
            status_code=429,
            detail={
                "error": "plan_limiet_bereikt",
                "plan": plan,
                "limiet": limit,
                "huidig": current,
                "upgrade_url": "/dashboard/billing",
            },
        )


# ══════════════════════════════════════════════════════════════════════════════
# Request / Response modellen
# ══════════════════════════════════════════════════════════════════════════════

class UserStoryRequest(BaseModel):
    beschrijving: str = Field(..., min_length=10, max_length=5000)
    context: str = Field(default="", max_length=2000)
    project_id: Optional[str] = None
    opslaan: bool = True


class RequirementsRequest(BaseModel):
    beschrijving: str = Field(..., min_length=10, max_length=5000)
    project_id: Optional[str] = None
    opslaan: bool = True


class GherkinRequest(BaseModel):
    user_story: str = Field(..., min_length=10, max_length=3000)
    item_id: Optional[str] = None
    opslaan: bool = True


class ImpactRequest(BaseModel):
    wijzigingsverzoek: str = Field(..., min_length=10, max_length=5000)
    project_id: Optional[str] = None
    gebruik_rag: bool = True
    opslaan: bool = True


class ProcessRequest(BaseModel):
    beschrijving: str = Field(..., min_length=10, max_length=5000)
    project_id: Optional[str] = None
    opslaan: bool = True


class QualityCheckRequest(BaseModel):
    item_id: str
    inhoud: Optional[str] = None   # Optioneel — anders uit DB ophalen


class ProjectCreateRequest(BaseModel):
    naam: str = Field(..., min_length=2, max_length=200)
    omschrijving: Optional[str] = None
    jira_project: Optional[str] = None
    ado_project: Optional[str] = None
    confluence_space: Optional[str] = None


class ProjectUpdateRequest(BaseModel):
    naam: Optional[str] = None
    omschrijving: Optional[str] = None
    status: Optional[str] = None
    jira_project: Optional[str] = None
    ado_project: Optional[str] = None
    confluence_space: Optional[str] = None


class ItemUpdateRequest(BaseModel):
    titel: Optional[str] = None
    inhoud: Optional[str] = None
    status: Optional[str] = None
    prioriteit: Optional[str] = None


class TemplateCreateRequest(BaseModel):
    naam: str = Field(..., min_length=2, max_length=200)
    type: str
    inhoud: str = Field(..., min_length=5)
    is_default: bool = False


class ConnectorCreateRequest(BaseModel):
    type: str  # jira | azure_devops | confluence
    base_url: str
    auth_type: str
    credentials: Dict[str, Any]


class PushJiraRequest(BaseModel):
    project_key: str
    prioriteit: str = "Medium"


class PushAdoRequest(BaseModel):
    work_item_type: str = "User Story"
    prioriteit: int = 2


class PushConfluenceRequest(BaseModel):
    space_key: str
    parent_id: Optional[str] = None


# ══════════════════════════════════════════════════════════════════════════════
# Hulpfunctie — item opslaan in DB
# ══════════════════════════════════════════════════════════════════════════════

async def _save_item(
    tenant_id: str,
    project_id: Optional[str],
    item_type: str,
    titel: str,
    inhoud: str,
    ai_model: str,
    author_id: str,
    supabase: Client,
) -> str:
    """Sla een FB-item op en geef het ID terug."""
    result = (
        supabase.table("fb_items")
        .insert({
            "tenant_id": tenant_id,
            "project_id": project_id,
            "type": item_type,
            "titel": titel,
            "inhoud": inhoud,
            "ai_model": ai_model,
            "author_id": author_id,
            "versie": 1,
            "created_at": datetime.utcnow().isoformat(),
            "updated_at": datetime.utcnow().isoformat(),
        })
        .execute()
    )
    row = (result.data or [{}])[0]
    item_id = row.get("id", "")

    # Schrijf eerste versie-record
    if item_id:
        supabase.table("fb_item_versies").insert({
            "item_id": item_id,
            "tenant_id": tenant_id,
            "versie": 1,
            "inhoud": inhoud,
            "ai_model": ai_model,
            "author_id": author_id,
            "created_at": datetime.utcnow().isoformat(),
        }).execute()

    return item_id


# ══════════════════════════════════════════════════════════════════════════════
# 4.1.2 — User Story genereren
# ══════════════════════════════════════════════════════════════════════════════

@router.post("/user-story", status_code=201)
async def generate_user_story_endpoint(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
    body: UserStoryRequest,
):
    """4.1.2 — Vrije tekst → Als [rol] wil ik [actie] zodat [reden] + acceptatiecriteria."""
    _require_editor(ctx)

    # Plan-limiet check
    current = await get_current_usage(ctx.tenant_id, supabase)
    _check_plan_limit(ctx, current)

    provider = _get_provider()
    result = await generate_user_story(
        beschrijving=body.beschrijving,
        provider=provider,
        context=body.context,
    )

    item_id = None
    if body.opslaan and body.project_id:
        item_id = await _save_item(
            tenant_id=ctx.tenant_id,
            project_id=body.project_id,
            item_type="user_story",
            titel=f"US: {result.actie[:80]}" if result.actie else body.beschrijving[:80],
            inhoud=result.as_markdown(),
            ai_model=result.model,
            author_id=ctx.user_id,
            supabase=supabase,
        )
        if item_id:
            await increment_usage(ctx.tenant_id, supabase)

    return {
        "item_id": item_id,
        "rol": result.rol,
        "actie": result.actie,
        "reden": result.reden,
        "acceptatiecriteria": result.acceptatiecriteria,
        "markdown": result.as_markdown(),
        "model": result.model,
    }


# ══════════════════════════════════════════════════════════════════════════════
# 4.1.3 — Requirements Analyzer (MoSCoW)
# ══════════════════════════════════════════════════════════════════════════════

@router.post("/requirements", status_code=201)
async def analyze_requirements_endpoint(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
    body: RequirementsRequest,
):
    """4.1.3 — Bedrijfsproces → MoSCoW requirements-analyse."""
    _require_editor(ctx)

    current = await get_current_usage(ctx.tenant_id, supabase)
    _check_plan_limit(ctx, current)

    provider = _get_provider()
    result = await analyze_requirements(beschrijving=body.beschrijving, provider=provider)

    item_id = None
    if body.opslaan and body.project_id:
        item_id = await _save_item(
            tenant_id=ctx.tenant_id,
            project_id=body.project_id,
            item_type="requirement",
            titel=f"Requirements: {body.beschrijving[:60]}",
            inhoud=result.as_markdown(),
            ai_model=result.model,
            author_id=ctx.user_id,
            supabase=supabase,
        )
        if item_id:
            await increment_usage(ctx.tenant_id, supabase, count=len(result.requirements))

    return {
        "item_id": item_id,
        "samenvatting": result.samenvatting,
        "requirements": [
            {
                "prioriteit": r.prioriteit,
                "categorie": r.categorie,
                "omschrijving": r.omschrijving,
                "rationale": r.rationale,
            }
            for r in result.requirements
        ],
        "markdown": result.as_markdown(),
        "model": result.model,
    }


# ══════════════════════════════════════════════════════════════════════════════
# 4.1.4 — Gherkin Acceptatiecriteria Generator
# ══════════════════════════════════════════════════════════════════════════════

@router.post("/gherkin", status_code=201)
async def generate_gherkin_endpoint(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
    body: GherkinRequest,
):
    """4.1.4 — User story → Gherkin Given/When/Then acceptatiecriteria."""
    _require_editor(ctx)

    provider = _get_provider()
    result = await generate_gherkin(user_story=body.user_story, provider=provider)

    item_id = None
    if body.opslaan and body.item_id:
        # Koppel acceptatiecriteria aan het parent item
        item_id = await _save_item(
            tenant_id=ctx.tenant_id,
            project_id=None,   # Geen project_id — gerelateerd via item_id context
            item_type="acceptatiecriterium",
            titel=f"Gherkin voor item {body.item_id[:8]}",
            inhoud=result.as_gherkin(),
            ai_model=result.model,
            author_id=ctx.user_id,
            supabase=supabase,
        )

    return {
        "item_id": item_id,
        "scenarios": result.scenarios,
        "gherkin": result.as_gherkin(),
        "model": result.model,
    }


# ══════════════════════════════════════════════════════════════════════════════
# 4.1.5 — Impact Analyse (RAG-verrijkt)
# ══════════════════════════════════════════════════════════════════════════════

@router.post("/impact", status_code=201)
async def analyze_impact_endpoint(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
    body: ImpactRequest,
):
    """4.1.5 — Wijzigingsverzoek → betrokken systemen + risico's via RAG."""
    _require_editor(ctx)

    current = await get_current_usage(ctx.tenant_id, supabase)
    _check_plan_limit(ctx, current)

    # RAG-context ophalen via Module 1A retrieval
    rag_context = ""
    if body.gebruik_rag:
        try:
            from rag.retrieval import retrieve_hybrid
            chunks = await retrieve_hybrid(
                query=body.wijzigingsverzoek,
                tenant_id=ctx.tenant_id,
                supabase=supabase,
                top_k=5,
            )
            rag_context = "\n\n".join(
                f"[Bron: {c.get('source_title', 'onbekend')}]\n{c.get('chunk_text', '')}"
                for c in (chunks or [])
            )
        except Exception as exc:
            logger.warning("RAG-ophalen mislukt voor impactanalyse: %s", exc)

    provider = _get_provider()
    result = await analyze_impact(
        wijzigingsverzoek=body.wijzigingsverzoek,
        provider=provider,
        rag_context=rag_context,
    )

    item_id = None
    if body.opslaan and body.project_id:
        item_id = await _save_item(
            tenant_id=ctx.tenant_id,
            project_id=body.project_id,
            item_type="impactanalyse",
            titel=f"Impactanalyse: {body.wijzigingsverzoek[:60]}",
            inhoud=result.as_markdown(),
            ai_model=result.model,
            author_id=ctx.user_id,
            supabase=supabase,
        )
        if item_id:
            await increment_usage(ctx.tenant_id, supabase)

    return {
        "item_id": item_id,
        "betrokken_systemen": result.betrokken_systemen,
        "risicos": result.risicos,
        "aanbevelingen": result.aanbevelingen,
        "risico_score": result.risico_score,
        "rag_bronnen": result.rag_bronnen,
        "markdown": result.as_markdown(),
        "model": result.model,
    }


# ══════════════════════════════════════════════════════════════════════════════
# 4.1.6 — Procesbeschrijving Generator
# ══════════════════════════════════════════════════════════════════════════════

@router.post("/process", status_code=201)
async def generate_process_endpoint(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
    body: ProcessRequest,
):
    """4.1.6 — Ruwe input → BPMN-tekst + swimlane beschrijving."""
    _require_editor(ctx)

    current = await get_current_usage(ctx.tenant_id, supabase)
    _check_plan_limit(ctx, current)

    provider = _get_provider()
    result = await generate_process_description(beschrijving=body.beschrijving, provider=provider)

    item_id = None
    if body.opslaan and body.project_id:
        item_id = await _save_item(
            tenant_id=ctx.tenant_id,
            project_id=body.project_id,
            item_type="procesbeschrijving",
            titel=f"Proces: {body.beschrijving[:60]}",
            inhoud=result.as_markdown(),
            ai_model=result.model,
            author_id=ctx.user_id,
            supabase=supabase,
        )
        if item_id:
            await increment_usage(ctx.tenant_id, supabase)

    return {
        "item_id": item_id,
        "bpmn_tekst": result.bpmn_tekst,
        "swimlanes": result.swimlanes,
        "markdown": result.as_markdown(),
        "model": result.model,
    }


# ══════════════════════════════════════════════════════════════════════════════
# 4.1.9 — Kwaliteitscheck
# ══════════════════════════════════════════════════════════════════════════════

@router.post("/quality-check")
async def quality_check_endpoint(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
    body: QualityCheckRequest,
):
    """4.1.9 — Beoordeel AI-gegenereerde output op volledigheid + SMART."""
    _require_editor(ctx)

    # Haal inhoud op uit DB als niet meegestuurd
    inhoud = body.inhoud
    item_type = "user_story"

    if not inhoud:
        row_result = (
            supabase.table("fb_items")
            .select("inhoud,type,tenant_id")
            .eq("id", body.item_id)
            .eq("tenant_id", ctx.tenant_id)
            .single()
            .execute()
        )
        row = row_result.data
        if not row:
            raise HTTPException(404, "Item niet gevonden")
        inhoud = row["inhoud"]
        item_type = row["type"]

    provider = _get_provider()
    result = await quality_check(artefact_type=item_type, inhoud=inhoud, provider=provider)

    # Sla score op in fb_items
    supabase.table("fb_items").update({
        "kwaliteits_score": result.score,
        "kwaliteits_feedback": result.feedback,
        "updated_at": datetime.utcnow().isoformat(),
    }).eq("id", body.item_id).eq("tenant_id", ctx.tenant_id).execute()

    return {
        "score": result.score,
        "volledigheid": result.volledigheid,
        "smart_score": result.smart_score,
        "feedback": result.feedback,
        "verbeterpunten": result.verbeterpunten,
        "model": result.model,
    }


# ══════════════════════════════════════════════════════════════════════════════
# 4.3.1–4.3.2 — Projecten CRUD
# ══════════════════════════════════════════════════════════════════════════════

@router.get("/projects")
async def list_projects(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
    status_filter: Optional[str] = Query(default=None),
):
    """4.3.1 — FB-projectoverzicht per tenant."""
    q = (
        supabase.table("fb_projecten")
        .select("*")
        .eq("tenant_id", ctx.tenant_id)
        .order("created_at", desc=True)
    )
    if status_filter:
        q = q.eq("status", status_filter)

    result = q.execute()
    return {"projects": result.data or [], "count": len(result.data or [])}


@router.post("/projects", status_code=201)
async def create_project(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
    body: ProjectCreateRequest,
):
    """Nieuw FB-project aanmaken."""
    _require_editor(ctx)

    result = supabase.table("fb_projecten").insert({
        "tenant_id": ctx.tenant_id,
        "naam": body.naam,
        "omschrijving": body.omschrijving,
        "jira_project": body.jira_project,
        "ado_project": body.ado_project,
        "confluence_space": body.confluence_space,
        "created_at": datetime.utcnow().isoformat(),
        "updated_at": datetime.utcnow().isoformat(),
    }).execute()

    row = (result.data or [{}])[0]
    return {"project": row}


@router.get("/projects/{project_id}")
async def get_project(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
    project_id: str,
):
    """Project detail inclusief item-aantallen."""
    result = (
        supabase.table("fb_projecten")
        .select("*")
        .eq("id", project_id)
        .eq("tenant_id", ctx.tenant_id)
        .single()
        .execute()
    )
    if not result.data:
        raise HTTPException(404, "Project niet gevonden")

    items_result = (
        supabase.table("fb_items")
        .select("id,type,status")
        .eq("project_id", project_id)
        .eq("tenant_id", ctx.tenant_id)
        .execute()
    )

    return {
        "project": result.data,
        "items": items_result.data or [],
        "totaal_items": len(items_result.data or []),
    }


@router.patch("/projects/{project_id}")
async def update_project(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
    project_id: str,
    body: ProjectUpdateRequest,
):
    """Project bijwerken."""
    _require_editor(ctx)

    updates = {k: v for k, v in body.model_dump(exclude_none=True).items()}
    if not updates:
        raise HTTPException(400, "Geen wijzigingen opgegeven")

    updates["updated_at"] = datetime.utcnow().isoformat()
    result = (
        supabase.table("fb_projecten")
        .update(updates)
        .eq("id", project_id)
        .eq("tenant_id", ctx.tenant_id)
        .execute()
    )
    row = (result.data or [{}])[0]
    return {"project": row}


# ══════════════════════════════════════════════════════════════════════════════
# 4.3.4 — Items CRUD
# ══════════════════════════════════════════════════════════════════════════════

@router.get("/items")
async def list_items(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
    project_id: Optional[str] = Query(default=None),
    item_type: Optional[str] = Query(default=None),
    item_status: Optional[str] = Query(default=None),
    limit: int = Query(default=50, le=200),
    offset: int = Query(default=0),
):
    """4.3.4 — Backlog-overzicht: alle FB-items per project."""
    q = (
        supabase.table("fb_items")
        .select("id,type,titel,status,prioriteit,ai_model,kwaliteits_score,versie,created_at")
        .eq("tenant_id", ctx.tenant_id)
        .order("created_at", desc=True)
        .limit(limit)
    )
    if project_id:
        q = q.eq("project_id", project_id)
    if item_type:
        q = q.eq("type", item_type)
    if item_status:
        q = q.eq("status", item_status)

    result = q.execute()
    return {"items": result.data or [], "count": len(result.data or []), "offset": offset}


@router.get("/items/{item_id}")
async def get_item(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
    item_id: str,
):
    """FB-item detail."""
    result = (
        supabase.table("fb_items")
        .select("*")
        .eq("id", item_id)
        .eq("tenant_id", ctx.tenant_id)
        .single()
        .execute()
    )
    if not result.data:
        raise HTTPException(404, "Item niet gevonden")
    return {"item": result.data}


@router.patch("/items/{item_id}")
async def update_item(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
    item_id: str,
    body: ItemUpdateRequest,
):
    """4.1.8 — FB-item bijwerken en nieuwe versie aanmaken."""
    _require_editor(ctx)

    # Haal huidige versie op
    cur = (
        supabase.table("fb_items")
        .select("versie,inhoud,type,ai_model")
        .eq("id", item_id)
        .eq("tenant_id", ctx.tenant_id)
        .single()
        .execute()
    )
    if not cur.data:
        raise HTTPException(404, "Item niet gevonden")

    updates = {k: v for k, v in body.model_dump(exclude_none=True).items()}
    if not updates:
        raise HTTPException(400, "Geen wijzigingen opgegeven")

    nieuwe_versie = cur.data["versie"] + 1 if "inhoud" in updates else cur.data["versie"]
    updates["versie"] = nieuwe_versie
    updates["updated_at"] = datetime.utcnow().isoformat()

    supabase.table("fb_items").update(updates).eq("id", item_id).eq("tenant_id", ctx.tenant_id).execute()

    # Versie-record aanmaken als inhoud is gewijzigd
    if "inhoud" in updates:
        supabase.table("fb_item_versies").insert({
            "item_id": item_id,
            "tenant_id": ctx.tenant_id,
            "versie": nieuwe_versie,
            "inhoud": updates["inhoud"],
            "ai_model": cur.data.get("ai_model", ""),
            "author_id": ctx.user_id,
            "created_at": datetime.utcnow().isoformat(),
        }).execute()

    return {"item_id": item_id, "versie": nieuwe_versie}


@router.delete("/items/{item_id}", status_code=204)
async def delete_item(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
    item_id: str,
):
    """FB-item verwijderen (admin vereist)."""
    _require_admin(ctx)

    supabase.table("fb_item_versies").delete().eq("item_id", item_id).execute()
    supabase.table("fb_items").delete().eq("id", item_id).eq("tenant_id", ctx.tenant_id).execute()


@router.get("/items/{item_id}/versions")
async def get_item_versions(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
    item_id: str,
):
    """4.1.8 — Versiegeschiedenis per FB-item."""
    result = (
        supabase.table("fb_item_versies")
        .select("versie,inhoud,ai_model,created_at")
        .eq("item_id", item_id)
        .eq("tenant_id", ctx.tenant_id)
        .order("versie", desc=True)
        .execute()
    )
    return {"versies": result.data or [], "count": len(result.data or [])}


# ══════════════════════════════════════════════════════════════════════════════
# 4.1.10 — Word-export
# ══════════════════════════════════════════════════════════════════════════════

@router.get("/export")
async def export_word(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
    project_id: str = Query(...),
    item_types: Optional[str] = Query(default=None),
):
    """4.1.10 — Exporteer FB-items als Word-document (.docx)."""
    _require_editor(ctx)

    # Project ophalen
    proj_result = (
        supabase.table("fb_projecten")
        .select("naam")
        .eq("id", project_id)
        .eq("tenant_id", ctx.tenant_id)
        .single()
        .execute()
    )
    project_naam = proj_result.data["naam"] if proj_result.data else "Onbekend project"

    # Items ophalen
    q = (
        supabase.table("fb_items")
        .select("*")
        .eq("project_id", project_id)
        .eq("tenant_id", ctx.tenant_id)
        .order("type")
    )
    if item_types:
        types_list = [t.strip() for t in item_types.split(",")]
        q = q.in_("type", types_list)

    items_result = q.execute()
    items = items_result.data or []

    if not items:
        raise HTTPException(404, "Geen items gevonden voor export")

    try:
        from fb.export import build_fb_document
        docx_bytes = build_fb_document(
            project_naam=project_naam,
            items=items,
            tenant_naam=ctx.tenant_slug,
        )
    except ImportError:
        raise HTTPException(503, "python-docx niet beschikbaar — exportfunctie niet actief")

    filename = f"fb_{project_naam.lower().replace(' ', '_')}.docx"
    return StreamingResponse(
        io.BytesIO(docx_bytes),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ══════════════════════════════════════════════════════════════════════════════
# 4.1.7 — Template-bibliotheek
# ══════════════════════════════════════════════════════════════════════════════

@router.get("/templates")
async def list_templates(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
    item_type: Optional[str] = Query(default=None),
):
    """4.1.7 — Klant-specifieke FB-templates ophalen."""
    q = (
        supabase.table("fb_templates")
        .select("*")
        .eq("tenant_id", ctx.tenant_id)
        .order("naam")
    )
    if item_type:
        q = q.eq("type", item_type)

    result = q.execute()
    return {"templates": result.data or [], "count": len(result.data or [])}


@router.post("/templates", status_code=201)
async def create_template(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
    body: TemplateCreateRequest,
):
    """4.1.7 — Nieuw FB-template aanmaken."""
    _require_editor(ctx)

    result = supabase.table("fb_templates").insert({
        "tenant_id": ctx.tenant_id,
        "naam": body.naam,
        "type": body.type,
        "inhoud": body.inhoud,
        "is_default": body.is_default,
        "created_at": datetime.utcnow().isoformat(),
    }).execute()

    return {"template": (result.data or [{}])[0]}


# ══════════════════════════════════════════════════════════════════════════════
# 4.2.10 — Connector-dashboard
# ══════════════════════════════════════════════════════════════════════════════

@router.get("/connectors")
async def list_connectors(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
):
    """4.2.10 — Overzicht van gekoppelde externe connectors."""
    result = (
        supabase.table("fb_connectors")
        .select("id,type,base_url,auth_type,actief,getest_op,created_at")
        .eq("tenant_id", ctx.tenant_id)
        .execute()
    )
    return {"connectors": result.data or []}


@router.post("/connectors", status_code=201)
async def create_connector(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
    body: ConnectorCreateRequest,
):
    """4.2.10 — Externe connector koppelen (Jira/ADO/Confluence)."""
    _require_admin(ctx)

    valid_types = {"jira", "azure_devops", "confluence"}
    if body.type not in valid_types:
        raise HTTPException(400, f"Ongeldig type: {body.type}. Kies uit: {valid_types}")

    result = supabase.table("fb_connectors").upsert({
        "tenant_id": ctx.tenant_id,
        "type": body.type,
        "base_url": body.base_url,
        "auth_type": body.auth_type,
        "credentials": body.credentials,
        "actief": True,
        "created_at": datetime.utcnow().isoformat(),
        "updated_at": datetime.utcnow().isoformat(),
    }).execute()

    return {"connector": (result.data or [{}])[0]}


@router.delete("/connectors/{connector_type}", status_code=204)
async def delete_connector(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
    connector_type: str,
):
    """Connector verwijderen."""
    _require_admin(ctx)

    supabase.table("fb_connectors").delete().eq(
        "tenant_id", ctx.tenant_id
    ).eq("type", connector_type).execute()


@router.post("/connectors/{connector_type}/test")
async def test_connector(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
    connector_type: str,
):
    """Test of de connector-verbinding werkt."""
    _require_admin(ctx)

    row_result = (
        supabase.table("fb_connectors")
        .select("*")
        .eq("tenant_id", ctx.tenant_id)
        .eq("type", connector_type)
        .single()
        .execute()
    )
    if not row_result.data:
        raise HTTPException(404, "Connector niet gevonden")

    try:
        connector = build_connector(row_result.data)
        ok = await connector.health()
    except ConnectorError as exc:
        ok = False
        logger.warning("Connector-test mislukt: %s", exc)
    except Exception as exc:
        ok = False
        logger.warning("Connector-test fout: %s", exc)

    # Update getest_op timestamp
    supabase.table("fb_connectors").update({
        "getest_op": datetime.utcnow().isoformat(),
        "actief": ok,
    }).eq("tenant_id", ctx.tenant_id).eq("type", connector_type).execute()

    if not ok:
        raise HTTPException(503, f"Verbinding met {connector_type} mislukt")

    return {"status": "verbonden", "type": connector_type}


# ══════════════════════════════════════════════════════════════════════════════
# 4.2.2 — Push naar Jira
# ══════════════════════════════════════════════════════════════════════════════

@router.post("/items/{item_id}/push-jira")
async def push_to_jira(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
    item_id: str,
    body: PushJiraRequest,
):
    """4.2.2 — Genereer user story → Jira Issue."""
    _require_editor(ctx)

    item_result = (
        supabase.table("fb_items")
        .select("*")
        .eq("id", item_id)
        .eq("tenant_id", ctx.tenant_id)
        .single()
        .execute()
    )
    if not item_result.data:
        raise HTTPException(404, "Item niet gevonden")
    item = item_result.data

    conn_result = (
        supabase.table("fb_connectors")
        .select("*")
        .eq("tenant_id", ctx.tenant_id)
        .eq("type", "jira")
        .single()
        .execute()
    )
    if not conn_result.data:
        raise HTTPException(404, "Geen Jira-connector geconfigureerd")

    try:
        client = build_connector(conn_result.data)
        assert isinstance(client, JiraClient)

        # Extraheer acceptatiecriteria uit inhoud (eenvoudige heuristiek)
        ac_lines = [
            line.lstrip("- ").strip()
            for line in item["inhoud"].split("\n")
            if line.strip().startswith("- ") and len(line) > 4
        ]

        issue_key = await client.push_item(
            project_key=body.project_key,
            titel=item["titel"],
            inhoud=item["inhoud"],
            acceptatiecriteria=ac_lines[:6],
            prioriteit=body.prioriteit,
        )
    except ConnectorError as exc:
        raise HTTPException(502, f"Jira-fout: {exc.message}")

    # Sla Jira-key op in item
    supabase.table("fb_items").update({
        "jira_issue_key": issue_key,
        "updated_at": datetime.utcnow().isoformat(),
    }).eq("id", item_id).execute()

    return {"jira_issue_key": issue_key, "jira_url": f"{conn_result.data['base_url']}/browse/{issue_key}"}


# ══════════════════════════════════════════════════════════════════════════════
# 4.2.5 — Push naar Azure DevOps
# ══════════════════════════════════════════════════════════════════════════════

@router.post("/items/{item_id}/push-ado")
async def push_to_ado(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
    item_id: str,
    body: PushAdoRequest,
):
    """4.2.5 — User story → Azure DevOps Work Item."""
    _require_editor(ctx)

    item_result = (
        supabase.table("fb_items")
        .select("*")
        .eq("id", item_id)
        .eq("tenant_id", ctx.tenant_id)
        .single()
        .execute()
    )
    if not item_result.data:
        raise HTTPException(404, "Item niet gevonden")
    item = item_result.data

    conn_result = (
        supabase.table("fb_connectors")
        .select("*")
        .eq("tenant_id", ctx.tenant_id)
        .eq("type", "azure_devops")
        .single()
        .execute()
    )
    if not conn_result.data:
        raise HTTPException(404, "Geen Azure DevOps-connector geconfigureerd")

    try:
        client = build_connector(conn_result.data)
        assert isinstance(client, AzureDevOpsClient)
        work_item_id = await client.push_item(
            titel=item["titel"],
            inhoud=item["inhoud"],
            work_item_type=body.work_item_type,
            prioriteit=body.prioriteit,
        )
    except ConnectorError as exc:
        raise HTTPException(502, f"Azure DevOps-fout: {exc.message}")

    supabase.table("fb_items").update({
        "ado_work_item_id": work_item_id,
        "updated_at": datetime.utcnow().isoformat(),
    }).eq("id", item_id).execute()

    conn = conn_result.data
    ado_url = f"{conn['base_url']}/{conn.get('credentials', {}).get('project', '')}/_workitems/edit/{work_item_id}"
    return {"ado_work_item_id": work_item_id, "ado_url": ado_url}


# ══════════════════════════════════════════════════════════════════════════════
# 4.2.8 — Push naar Confluence
# ══════════════════════════════════════════════════════════════════════════════

@router.post("/items/{item_id}/push-confluence")
async def push_to_confluence(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
    item_id: str,
    body: PushConfluenceRequest,
):
    """4.2.8 — AI-gegenereerde requirements → Confluence pagina."""
    _require_editor(ctx)

    item_result = (
        supabase.table("fb_items")
        .select("*")
        .eq("id", item_id)
        .eq("tenant_id", ctx.tenant_id)
        .single()
        .execute()
    )
    if not item_result.data:
        raise HTTPException(404, "Item niet gevonden")
    item = item_result.data

    conn_result = (
        supabase.table("fb_connectors")
        .select("*")
        .eq("tenant_id", ctx.tenant_id)
        .eq("type", "confluence")
        .single()
        .execute()
    )
    if not conn_result.data:
        raise HTTPException(404, "Geen Confluence-connector geconfigureerd")

    try:
        client = build_connector(conn_result.data)
        assert isinstance(client, ConfluenceClient)

        # Markdownm → simpele HTML voor Confluence storage format
        html_content = f"<p>{item['inhoud'].replace(chr(10), '</p><p>')}</p>"

        page_id = await client.create_page(
            space_key=body.space_key,
            titel=item["titel"],
            inhoud_html=html_content,
            parent_id=body.parent_id,
        )
    except ConnectorError as exc:
        raise HTTPException(502, f"Confluence-fout: {exc.message}")

    supabase.table("fb_items").update({
        "confluence_page_id": page_id,
        "updated_at": datetime.utcnow().isoformat(),
    }).eq("id", item_id).execute()

    conf_url = f"{conn_result.data['base_url']}/pages/{page_id}"
    return {"confluence_page_id": page_id, "confluence_url": conf_url}


# ══════════════════════════════════════════════════════════════════════════════
# 4.4.1 — Plan-gebruik
# ══════════════════════════════════════════════════════════════════════════════

@router.get("/usage")
async def get_usage(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
):
    """4.4.1 — Maandelijks FB-item gebruik vs plan-limiet."""
    current = await get_current_usage(ctx.tenant_id, supabase)
    plan = ctx.stripe_status if ctx.stripe_status in ("starter", "pro", "business") else "starter"
    limit = get_fb_limit(plan)

    return {
        "current_items": current,
        "limit": limit,
        "remaining": max(0, limit - current),
        "plan": plan,
        "percentage": round((current / limit) * 100, 1) if limit > 0 else 0,
    }
