# WBS 1A.8.1–1A.8.5 — Klant-systeem configuratie API
import json
from typing import Annotated, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from supabase import Client

from core.config import Settings, get_settings
from core.database import get_supabase
from core.encryption import decrypt_credentials, encrypt_credentials
from core.tenant import CurrentTenant
from extractors.registry import get_extractor, ExtractorConfig, list_supported_systems
from ollama.client import OllamaClient

router = APIRouter()


# ── Models ────────────────────────────────────────────────────────

class SysteemCreate(BaseModel):
    source_system: str = Field(..., description="exact_online | afas | m365 | sql | api")
    label: Optional[str] = Field(None, max_length=80)
    credentials: dict = Field(..., description="Onversleutelde credentials — worden meteen encrypted opgeslagen")


class SysteemUpdate(BaseModel):
    label: Optional[str] = Field(None, max_length=80)
    credentials: Optional[dict] = None
    enabled: Optional[bool] = None


class SysteemOut(BaseModel):
    id: str
    source_system: str
    label: Optional[str]
    enabled: bool
    created_at: str


# ── Helpers ───────────────────────────────────────────────────────

def _row_to_out(row: dict) -> SysteemOut:
    return SysteemOut(
        id=row["id"],
        source_system=row["source_system"],
        label=row.get("label"),
        enabled=row.get("enabled", True),
        created_at=row["created_at"],
    )


# ── CRUD ──────────────────────────────────────────────────────────

@router.get("/systemen")
async def list_systemen(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
) -> List[SysteemOut]:
    """List all connected source systems for the current tenant."""
    result = (
        supabase.table("klant_systeem_config")
        .select("id,source_system,label,enabled,created_at")
        .eq("tenant_id", ctx.tenant_id)
        .order("created_at")
        .execute()
    )
    return [_row_to_out(r) for r in result.data or []]


@router.post("/systemen", status_code=201)
async def create_systeem(
    body: SysteemCreate,
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
) -> SysteemOut:
    """Add a new source-system connection. Credentials are AES-256-GCM encrypted."""
    if body.source_system not in list_supported_systems():
        raise HTTPException(
            status_code=422,
            detail=f"Onbekend bronsysteem. Beschikbaar: {list_supported_systems()}",
        )

    encrypted = encrypt_credentials(body.credentials)
    result = (
        supabase.table("klant_systeem_config")
        .insert({
            "tenant_id": ctx.tenant_id,
            "source_system": body.source_system,
            "label": body.label or body.source_system.replace("_", " ").title(),
            "credentials_encrypted": encrypted.decode(),
            "enabled": True,
        })
        .execute()
    )
    if not result.data:
        raise HTTPException(status_code=500, detail="Opslaan mislukt")
    return _row_to_out(result.data[0])


@router.patch("/systemen/{systeem_id}")
async def update_systeem(
    systeem_id: str,
    body: SysteemUpdate,
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
) -> SysteemOut:
    """Update label, enabled flag, or credentials."""
    updates: dict = {}
    if body.label is not None:
        updates["label"] = body.label
    if body.enabled is not None:
        updates["enabled"] = body.enabled
    if body.credentials is not None:
        updates["credentials_encrypted"] = encrypt_credentials(body.credentials).decode()

    if not updates:
        raise HTTPException(status_code=422, detail="Geen velden om bij te werken")

    result = (
        supabase.table("klant_systeem_config")
        .update(updates)
        .eq("id", systeem_id)
        .eq("tenant_id", ctx.tenant_id)
        .execute()
    )
    if not result.data:
        raise HTTPException(status_code=404, detail="Systeem niet gevonden")
    return _row_to_out(result.data[0])


@router.delete("/systemen/{systeem_id}", status_code=204)
async def delete_systeem(
    systeem_id: str,
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
) -> None:
    """Remove a source-system connection and all its indexed documents."""
    # Verify ownership
    check = (
        supabase.table("klant_systeem_config")
        .select("id")
        .eq("id", systeem_id)
        .eq("tenant_id", ctx.tenant_id)
        .execute()
    )
    if not check.data:
        raise HTTPException(status_code=404, detail="Systeem niet gevonden")

    # Soft-delete all documents for this system
    config_row = (
        supabase.table("klant_systeem_config")
        .select("source_system")
        .eq("id", systeem_id)
        .execute()
    )
    if config_row.data:
        source_system = config_row.data[0]["source_system"]
        supabase.table("klant_systeem_documents").update({"actief": False}).eq(
            "tenant_id", ctx.tenant_id
        ).eq("bron_systeem", source_system).execute()

    supabase.table("klant_systeem_config").delete().eq("id", systeem_id).execute()


# ── Verbindingstest (WBS 1A.8.4) ─────────────────────────────────

@router.post("/systemen/{systeem_id}/test-verbinding")
async def test_verbinding(
    systeem_id: str,
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
) -> dict:
    """Test if the stored credentials for a system are still valid."""
    row = (
        supabase.table("klant_systeem_config")
        .select("source_system,credentials_encrypted")
        .eq("id", systeem_id)
        .eq("tenant_id", ctx.tenant_id)
        .execute()
    )
    if not row.data:
        raise HTTPException(status_code=404, detail="Systeem niet gevonden")

    data = row.data[0]
    try:
        creds = decrypt_credentials(data["credentials_encrypted"].encode())
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Credentials decryptie mislukt: {exc}")

    config = ExtractorConfig(
        tenant_id=ctx.tenant_id,
        source_system=data["source_system"],
        credentials=creds,
    )
    try:
        extractor = get_extractor(config)
        await extractor.test_connection()
        return {"status": "ok", "bericht": "Verbinding succesvol"}
    except Exception as exc:
        raise HTTPException(status_code=422, detail=str(exc))


# ── Data-preview (WBS 1A.8.5) ────────────────────────────────────

@router.get("/systemen/{systeem_id}/preview")
async def data_preview(
    systeem_id: str,
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
) -> dict:
    """Return anonymised preview: record counts and last sync per source system."""
    row = (
        supabase.table("klant_systeem_config")
        .select("source_system,label")
        .eq("id", systeem_id)
        .eq("tenant_id", ctx.tenant_id)
        .execute()
    )
    if not row.data:
        raise HTTPException(status_code=404, detail="Systeem niet gevonden")

    source_system = row.data[0]["source_system"]

    # Count active documents (metadata only — no content returned)
    count_result = (
        supabase.table("klant_systeem_documents")
        .select("id", count="exact")
        .eq("tenant_id", ctx.tenant_id)
        .eq("bron_systeem", source_system)
        .eq("actief", True)
        .execute()
    )

    # Last sync run
    sync_result = (
        supabase.table("klant_sync_runs")
        .select("gestart_op,voltooid_op,records_verwerkt,status")
        .eq("tenant_id", ctx.tenant_id)
        .eq("bron_systeem", source_system)
        .order("gestart_op", desc=True)
        .limit(1)
        .execute()
    )

    last_sync = sync_result.data[0] if sync_result.data else None

    return {
        "source_system": source_system,
        "label": row.data[0]["label"],
        "chunks_geindexeerd": count_result.count or 0,
        "laatste_sync": last_sync,
    }
