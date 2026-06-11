# WBS 2.1.3 + 2.1.5 + 2.2.3 + 2.2.4 + 2.2.2 + 2.4.x
# Module 2 — Kennisbank Zoeksysteem: volledige FastAPI router
"""
Routes:
  GET    /api/v1/search                      — 2.1.2 hybride zoekactie
  GET    /api/v1/kennisbank/items            — lijst gepubliceerde items
  POST   /api/v1/kennisbank/items            — nieuw artikel aanmaken + auto-tagging + embed
  GET    /api/v1/kennisbank/items/{slug}     — artikel ophalen + views++
  PATCH  /api/v1/kennisbank/items/{id}       — artikel bijwerken (+ versie)
  DELETE /api/v1/kennisbank/items/{id}       — verwijderen (admin/owner)
  GET    /api/v1/kennisbank/items/{id}/versions — 2.2.3 versiegeschiedenis
  POST   /api/v1/kennisbank/import           — 2.2.2 bulkimport CSV/Excel
  GET    /api/v1/kennisbank/categories       — 2.1.5 categorieën ophalen
  POST   /api/v1/kennisbank/categories       — categorie aanmaken
  GET    /api/v1/kennisbank/analytics        — 2.4.1 meest gezocht + zero-result
  GET    /api/v1/kennisbank/analytics/export — 2.4.3 zero-result CSV export
"""
import io
import logging
import re
import unicodedata
from datetime import datetime, timezone
from typing import Annotated, List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from supabase import Client

from api.chat import get_llm_provider
from core.database import get_supabase
from core.tenant import CurrentTenant, get_current_tenant
from kennisbank.auto_tagger import generate_tags
from kennisbank.bulk_import import bulk_import_csv, bulk_import_excel
from kennisbank.hybrid_search import search_kennisbank
from llm.llm_provider import BaseLLMProvider

router = APIRouter()
logger = logging.getLogger(__name__)

LLMProvider = Annotated[BaseLLMProvider, Depends(get_llm_provider)]


# ── Helpers ───────────────────────────────────────────────────────────────────

def _slugify(text: str) -> str:
    text = unicodedata.normalize("NFD", text)
    text = text.encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^a-z0-9]+", "-", text.lower())
    return text.strip("-")[:100]


def _strip_html(html: str) -> str:
    return re.sub(r"<[^>]+>", " ", html).strip()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _require_editor(ctx: CurrentTenant) -> CurrentTenant:
    if ctx.role not in ("admin", "owner", "editor"):
        raise HTTPException(status_code=403, detail={"error": "Editor-toegang vereist", "code": "EDITOR_REQUIRED"})
    return ctx


def _require_admin(ctx: CurrentTenant) -> CurrentTenant:
    if ctx.role not in ("admin", "owner"):
        raise HTTPException(status_code=403, detail={"error": "Admin-toegang vereist", "code": "ADMIN_REQUIRED"})
    return ctx


# ── Pydantic schemas ──────────────────────────────────────────────────────────

class KennisbankItemCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=300)
    body: str = Field(..., min_length=1)
    tags: List[str] = Field(default_factory=list)
    category_id: Optional[str] = None
    status: str = Field(default="concept", pattern="^(concept|gepubliceerd|gearchiveerd)$")
    slug: Optional[str] = None


class KennisbankItemUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=300)
    body: Optional[str] = None
    tags: Optional[List[str]] = None
    category_id: Optional[str] = None
    status: Optional[str] = Field(None, pattern="^(concept|gepubliceerd|gearchiveerd)$")


class CategoryCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    slug: Optional[str] = None
    description: Optional[str] = None
    parent_id: Optional[str] = None
    sort_order: int = 0


# ══════════════════════════════════════════════════════════════════════════════
# 2.1.2 — GET /search
# ══════════════════════════════════════════════════════════════════════════════

@router.get("/search")
async def search(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
    provider: LLMProvider,
    q: str = Query(..., min_length=1, max_length=500),
    tags: Optional[str] = Query(default=None, description="Kommagescheiden tags"),
    category_id: Optional[str] = Query(default=None),
    limit: int = Query(default=10, ge=1, le=50),
) -> dict:
    """Hybride zoekactie: vector similarity + Dutch FTS."""
    from ollama.client import OllamaClient
    from core.config import get_settings
    settings = get_settings()
    ollama = OllamaClient(base_url=settings.ollama_base_url)

    tag_list = [t.strip() for t in tags.split(",") if t.strip()] if tags else None

    results = await search_kennisbank(
        query=q,
        tenant_id=ctx.tenant_id,
        supabase=supabase,
        ollama=ollama,
        limit=limit,
        category_id=category_id,
        tags=tag_list,
    )

    return {
        "query": q,
        "results": [
            {
                "id": r.id,
                "title": r.title,
                "slug": r.slug,
                "snippet": r.body_plain,
                "tags": r.tags,
                "category_id": r.category_id,
                "views": r.views,
                "score": r.combined_score,
                "updated_at": r.updated_at,
            }
            for r in results
        ],
        "count": len(results),
    }


# ══════════════════════════════════════════════════════════════════════════════
# 2.1.3 — CRUD artikelen
# ══════════════════════════════════════════════════════════════════════════════

@router.get("/kennisbank/items")
def list_items(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
    status_filter: Optional[str] = Query(default=None, alias="status"),
    category_id: Optional[str] = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> dict:
    """Lijst van kennisbankartikelen (gepubliceerd voor iedereen, alle statussen voor editors)."""
    query = (
        supabase.table("knowledge_items")
        .select("id, title, slug, tags, category_id, status, views, version, created_at, updated_at")
        .eq("tenant_id", ctx.tenant_id)
        .order("updated_at", desc=True)
        .range(offset, offset + limit - 1)
    )

    # Niet-editors zien alleen gepubliceerde items
    if ctx.role not in ("admin", "owner", "editor"):
        query = query.eq("status", "gepubliceerd")
    elif status_filter:
        query = query.eq("status", status_filter)

    if category_id:
        query = query.eq("category_id", category_id)

    result = query.execute()
    return {"items": result.data or [], "count": len(result.data or [])}


@router.post("/kennisbank/items", status_code=201)
async def create_item(
    body: KennisbankItemCreate,
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
    provider: LLMProvider,
) -> dict:
    """Nieuw kennisbankartikel aanmaken. Auto-tagging + embedding."""
    _require_editor(ctx)

    body_plain = _strip_html(body.body)
    slug = body.slug or _slugify(body.title)
    tags = body.tags

    # Auto-tagging als leeg
    if not tags:
        tags = await generate_tags(body.title, body_plain, provider)

    # Embedding
    from ollama.client import OllamaClient
    from core.config import get_settings
    settings = get_settings()
    ollama = OllamaClient(base_url=settings.ollama_base_url)
    embedding = None
    try:
        embedding = await ollama.embed(body_plain[:2000])
    except Exception as exc:
        logger.debug("Embedding create_item mislukt: %s", exc)

    now = _now()
    record = {
        "tenant_id": ctx.tenant_id,
        "title": body.title,
        "slug": slug,
        "body": body.body,
        "body_plain": body_plain,
        "status": body.status,
        "tags": tags,
        "author_id": ctx.user_id,
        "version": 1,
        "created_at": now,
        "updated_at": now,
    }
    if body.category_id:
        record["category_id"] = body.category_id
    if embedding is not None:
        record["embedding"] = embedding

    try:
        result = supabase.table("knowledge_items").insert(record).execute()
    except Exception as exc:
        if "unique" in str(exc).lower():
            raise HTTPException(status_code=409, detail={"error": f"Slug '{slug}' bestaat al", "code": "DUPLICATE_SLUG"})
        raise HTTPException(status_code=500, detail={"error": str(exc)})

    return {"item": result.data[0] if result.data else record}


@router.get("/kennisbank/items/{slug}")
def get_item(
    slug: str,
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
) -> dict:
    """Artikel ophalen op slug. Verhoogt views-teller."""
    result = (
        supabase.table("knowledge_items")
        .select("*")
        .eq("tenant_id", ctx.tenant_id)
        .eq("slug", slug)
        .single()
        .execute()
    )
    if not result.data:
        raise HTTPException(status_code=404, detail={"error": "Artikel niet gevonden", "code": "NOT_FOUND"})

    item = result.data
    # Niet-editors mogen alleen gepubliceerde items zien
    if ctx.role not in ("admin", "owner", "editor") and item["status"] != "gepubliceerd":
        raise HTTPException(status_code=404, detail={"error": "Artikel niet gevonden", "code": "NOT_FOUND"})

    # Views verhogen (fire-and-forget)
    try:
        supabase.table("knowledge_items").update({"views": item["views"] + 1}).eq("id", item["id"]).execute()
    except Exception:
        pass

    return {"item": item}


@router.patch("/kennisbank/items/{item_id}")
async def update_item(
    item_id: str,
    body: KennisbankItemUpdate,
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
    provider: LLMProvider,
) -> dict:
    """Artikel bijwerken. Slaat vorige versie op in versiegeschiedenis."""
    _require_editor(ctx)

    # Huidige versie ophalen
    current_result = (
        supabase.table("knowledge_items")
        .select("*")
        .eq("id", item_id)
        .eq("tenant_id", ctx.tenant_id)
        .single()
        .execute()
    )
    if not current_result.data:
        raise HTTPException(status_code=404, detail={"error": "Artikel niet gevonden", "code": "NOT_FOUND"})

    current = current_result.data
    now = _now()

    # Sla huidige versie op (2.2.3)
    try:
        supabase.table("knowledge_item_versions").insert({
            "item_id": item_id,
            "tenant_id": ctx.tenant_id,
            "version": current["version"],
            "title": current["title"],
            "body": current["body"],
            "tags": current["tags"],
            "status": current["status"],
            "author_id": ctx.user_id,
            "created_at": now,
        }).execute()
    except Exception as exc:
        logger.debug("Versie opslaan mislukt: %s", exc)

    updates: dict = {"updated_at": now, "version": current["version"] + 1}

    if body.title is not None:
        updates["title"] = body.title
    if body.body is not None:
        updates["body"] = body.body
        updates["body_plain"] = _strip_html(body.body)
        # Herbereken embedding
        try:
            from ollama.client import OllamaClient
            from core.config import get_settings
            settings = get_settings()
            ollama = OllamaClient(base_url=settings.ollama_base_url)
            embedding = await ollama.embed(updates["body_plain"][:2000])
            updates["embedding"] = embedding
        except Exception:
            pass
    if body.tags is not None:
        updates["tags"] = body.tags
    elif body.body is not None and not current["tags"]:
        # Auto-tag als body veranderd maar geen tags
        try:
            new_plain = updates.get("body_plain", current["body_plain"])
            updates["tags"] = await generate_tags(
                updates.get("title", current["title"]), new_plain, provider
            )
        except Exception:
            pass
    if body.category_id is not None:
        updates["category_id"] = body.category_id
    if body.status is not None:
        updates["status"] = body.status

    result = supabase.table("knowledge_items").update(updates).eq("id", item_id).execute()
    return {"item": result.data[0] if result.data else {**current, **updates}}


@router.delete("/kennisbank/items/{item_id}", status_code=204)
def delete_item(
    item_id: str,
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
) -> None:
    """Verwijder een artikel (admin/owner only)."""
    _require_admin(ctx)
    result = (
        supabase.table("knowledge_items")
        .select("id")
        .eq("id", item_id)
        .eq("tenant_id", ctx.tenant_id)
        .execute()
    )
    if not result.data:
        raise HTTPException(status_code=404, detail={"error": "Artikel niet gevonden", "code": "NOT_FOUND"})
    supabase.table("knowledge_items").delete().eq("id", item_id).execute()


# ── 2.2.3 Versiegeschiedenis ────────────────────────────────────────────────

@router.get("/kennisbank/items/{item_id}/versions")
def get_versions(
    item_id: str,
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
) -> dict:
    """Versiegeschiedenis van een artikel."""
    _require_editor(ctx)
    result = (
        supabase.table("knowledge_item_versions")
        .select("id, version, title, tags, status, author_id, created_at")
        .eq("item_id", item_id)
        .eq("tenant_id", ctx.tenant_id)
        .order("version", desc=True)
        .execute()
    )
    return {"versions": result.data or [], "count": len(result.data or [])}


# ── 2.2.2 Bulkimport ────────────────────────────────────────────────────────

@router.post("/kennisbank/import", status_code=202)
async def bulk_import(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
    provider: LLMProvider,
    file: UploadFile = File(...),
) -> dict:
    """
    Bulkimport van CSV of Excel (.csv, .xlsx).
    Verwachte kolommen: title, body, tags, category_slug, status.
    """
    _require_editor(ctx)

    content = await file.read()
    filename = (file.filename or "").lower()

    from ollama.client import OllamaClient
    from core.config import get_settings
    settings = get_settings()
    ollama = OllamaClient(base_url=settings.ollama_base_url)

    if filename.endswith(".xlsx"):
        result = await bulk_import_excel(content, ctx.tenant_id, supabase, ollama, provider, ctx.user_id)
    elif filename.endswith(".csv"):
        result = await bulk_import_csv(content, ctx.tenant_id, supabase, ollama, provider, ctx.user_id)
    else:
        raise HTTPException(status_code=422, detail={"error": "Alleen .csv of .xlsx bestanden toegestaan", "code": "INVALID_FILE_TYPE"})

    return {
        "total": result.total,
        "created": result.created,
        "updated": result.updated,
        "skipped": result.skipped,
        "errors": result.errors[:20],  # max 20 foutmeldingen teruggeven
    }


# ══════════════════════════════════════════════════════════════════════════════
# 2.1.5 — Categorieën
# ══════════════════════════════════════════════════════════════════════════════

@router.get("/kennisbank/categories")
def list_categories(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
) -> dict:
    """Categoriestructuur ophalen (plat, gesorteerd op sort_order)."""
    result = (
        supabase.table("knowledge_categories")
        .select("*")
        .eq("tenant_id", ctx.tenant_id)
        .order("sort_order")
        .execute()
    )
    return {"categories": result.data or []}


@router.post("/kennisbank/categories", status_code=201)
def create_category(
    body: CategoryCreate,
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
) -> dict:
    """Nieuwe categorie aanmaken."""
    _require_editor(ctx)
    slug = body.slug or _slugify(body.name)
    record = {
        "tenant_id": ctx.tenant_id,
        "name": body.name,
        "slug": slug,
        "description": body.description,
        "parent_id": body.parent_id,
        "sort_order": body.sort_order,
    }
    try:
        result = supabase.table("knowledge_categories").insert(record).execute()
    except Exception as exc:
        if "unique" in str(exc).lower():
            raise HTTPException(status_code=409, detail={"error": f"Slug '{slug}' bestaat al", "code": "DUPLICATE_SLUG"})
        raise HTTPException(status_code=500, detail={"error": str(exc)})
    return {"category": result.data[0] if result.data else record}


# ══════════════════════════════════════════════════════════════════════════════
# 2.4.1 + 2.4.2 + 2.4.3 — Analytics
# ══════════════════════════════════════════════════════════════════════════════

@router.get("/kennisbank/analytics")
def get_analytics(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
    days: int = Query(default=30, ge=1, le=365),
) -> dict:
    """
    2.4.1 — Meest gezochte termen (30 dagen)
    2.4.2 — Artikelen zonder views
    """
    _require_editor(ctx)

    # Top-zoekopdrachten
    try:
        search_result = (
            supabase.table("search_logs")
            .select("query, result_count")
            .eq("tenant_id", ctx.tenant_id)
            .gte("created_at", f"now() - interval '{days} days'")
            .execute()
        )
        rows = search_result.data or []
    except Exception:
        rows = []

    # Tellen per term
    term_counts: dict = {}
    zero_result_terms: dict = {}
    for r in rows:
        q = r.get("query", "").strip().lower()
        if not q:
            continue
        term_counts[q] = term_counts.get(q, 0) + 1
        if r.get("result_count", 0) == 0:
            zero_result_terms[q] = zero_result_terms.get(q, 0) + 1

    top_terms = sorted(term_counts.items(), key=lambda x: x[1], reverse=True)[:20]
    top_zero = sorted(zero_result_terms.items(), key=lambda x: x[1], reverse=True)[:20]

    # 2.4.2 — Artikelen zonder views
    try:
        no_views_result = (
            supabase.table("knowledge_items")
            .select("id, title, slug, created_at")
            .eq("tenant_id", ctx.tenant_id)
            .eq("status", "gepubliceerd")
            .eq("views", 0)
            .order("created_at")
            .limit(50)
            .execute()
        )
        no_views = no_views_result.data or []
    except Exception:
        no_views = []

    return {
        "period_days": days,
        "total_searches": len(rows),
        "top_terms": [{"query": q, "count": c} for q, c in top_terms],
        "zero_result_terms": [{"query": q, "count": c} for q, c in top_zero],
        "articles_without_views": no_views,
        "articles_without_views_count": len(no_views),
    }


@router.get("/kennisbank/analytics/export")
def export_zero_results(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
    days: int = Query(default=30, ge=1, le=365),
) -> StreamingResponse:
    """
    2.4.3 — Zero-result zoekopdrachten als CSV exporteren.
    """
    _require_editor(ctx)

    try:
        result = (
            supabase.table("search_logs")
            .select("query, created_at")
            .eq("tenant_id", ctx.tenant_id)
            .eq("result_count", 0)
            .gte("created_at", f"now() - interval '{days} days'")
            .order("created_at", desc=True)
            .limit(1000)
            .execute()
        )
        rows = result.data or []
    except Exception:
        rows = []

    # CSV genereren
    output = io.StringIO()
    writer = __import__("csv").writer(output)
    writer.writerow(["zoekopdracht", "datum"])
    for r in rows:
        writer.writerow([r.get("query", ""), r.get("created_at", "")])

    output.seek(0)
    return StreamingResponse(
        io.BytesIO(output.getvalue().encode("utf-8-sig")),  # BOM voor Excel
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=zero_results_{days}d.csv"},
    )
