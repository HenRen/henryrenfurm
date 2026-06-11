# WBS 3.1.1 + 3.1.2 — Tenant workspace activatie + Stripe webhook koppeling
"""
TenantWorkspaceService — beheert n8n workspaces per tenant.

Bij activatie (Stripe checkout.session.completed):
  1. Maak een n8n workspace/tag aan voor de tenant
  2. Importeer standaard-templates
  3. Sla workspace-metadata op in Supabase (tenant_n8n_workspaces)

Stripe webhook → activate_tenant_workspace() aanroepen via bestaand webhook-systeem.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Dict, List, Optional

from n8n.client import N8nClient, N8nApiError

logger = logging.getLogger(__name__)


class WorkspaceActivationResult:
    def __init__(self, *, tenant_id: str, workspace_id: str,
                 templates_imported: int, errors: List[str]):
        self.tenant_id = tenant_id
        self.workspace_id = workspace_id
        self.templates_imported = templates_imported
        self.errors = errors
        self.success = len(errors) == 0


async def activate_tenant_workspace(
    tenant_id: str,
    tenant_slug: str,
    supabase,
    n8n_client: N8nClient,
    template_jsons: Optional[List[Dict]] = None,
) -> WorkspaceActivationResult:
    """
    Activeert een n8n workspace voor een nieuwe tenant.
    Aanroepen vanuit Stripe checkout.session.completed webhook handler.

    Parameters
    ----------
    tenant_id       : tenant UUID
    tenant_slug     : korte naam voor subdomain / tag
    supabase        : Supabase client (service-role)
    n8n_client      : N8nClient voor de gedeelde n8n instance
    template_jsons  : optionele lijst van template-dicts die direct geïmporteerd worden
    """
    errors: List[str] = []
    imported = 0
    workspace_id = f"tenant-{tenant_slug}"  # tag/namespace identifier

    # 1. Importeer standaard-templates
    if template_jsons:
        for tpl in template_jsons:
            try:
                # Voeg tenant-tag toe aan template
                tpl_copy = dict(tpl)
                tpl_copy.setdefault("tags", [])
                if isinstance(tpl_copy["tags"], list):
                    tpl_copy["tags"].append({"name": f"tenant:{tenant_slug}"})
                await n8n_client.create_workflow(tpl_copy)
                imported += 1
            except N8nApiError as exc:
                errors.append(f"Template import mislukt: {exc}")
                logger.warning("Template import fout voor tenant %s: %s", tenant_slug, exc)

    # 2. Sla workspace-record op in Supabase
    try:
        now = datetime.now(timezone.utc).isoformat()
        supabase.table("tenant_n8n_workspaces").upsert({
            "tenant_id": tenant_id,
            "workspace_id": workspace_id,
            "tenant_slug": tenant_slug,
            "templates_imported": imported,
            "activated_at": now,
            "updated_at": now,
        }, on_conflict="tenant_id").execute()
    except Exception as exc:
        errors.append(f"Workspace opslaan mislukt: {exc}")
        logger.error("Workspace DB fout voor tenant %s: %s", tenant_slug, exc)

    return WorkspaceActivationResult(
        tenant_id=tenant_id,
        workspace_id=workspace_id,
        templates_imported=imported,
        errors=errors,
    )


async def get_tenant_workspace(tenant_id: str, supabase) -> Optional[Dict]:
    """Haal workspace-metadata op voor een tenant."""
    try:
        result = (
            supabase.table("tenant_n8n_workspaces")
            .select("*")
            .eq("tenant_id", tenant_id)
            .single()
            .execute()
        )
        return result.data
    except Exception:
        return None
