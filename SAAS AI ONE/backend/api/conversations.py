import logging
from typing import Annotated, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from supabase import Client

from core.database import get_supabase
from core.tenant import CurrentTenant

router = APIRouter()
logger = logging.getLogger(__name__)


# ── Response models ───────────────────────────────────────────────────────────

class MessageOut(BaseModel):
    id: str
    role: str
    content: str
    created_at: str


class ConversationOut(BaseModel):
    id: str
    title: str
    created_at: str
    updated_at: str


class ConversationDetailOut(ConversationOut):
    messages: List[MessageOut]


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("/chat/conversations")
def list_conversations(
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
) -> dict:
    """
    List all conversations for the current tenant, newest first.
    Returns id, title, created_at, updated_at — no messages included.
    """
    result = (
        supabase.table("conversations")
        .select("id, title, created_at, updated_at")
        .eq("tenant_id", ctx.tenant_id)
        .order("updated_at", desc=True)
        .execute()
    )
    items = [ConversationOut(**row) for row in (result.data or [])]
    return {"data": [i.model_dump() for i in items], "meta": {"count": len(items)}}


@router.get("/chat/conversations/{conversation_id}")
def get_conversation(
    conversation_id: str,
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
) -> dict:
    """
    Retrieve a single conversation with all its messages, ordered by creation time.
    Returns 404 if the conversation doesn't belong to this tenant.
    """
    conv_result = (
        supabase.table("conversations")
        .select("id, title, created_at, updated_at")
        .eq("id", conversation_id)
        .eq("tenant_id", ctx.tenant_id)
        .maybeSingle()
        .execute()
    )
    if not conv_result.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": "Gesprek niet gevonden", "code": "CONVERSATION_NOT_FOUND"},
        )

    msg_result = (
        supabase.table("messages")
        .select("id, role, content, created_at")
        .eq("conversation_id", conversation_id)
        .order("created_at", desc=False)
        .execute()
    )
    messages = [MessageOut(**m) for m in (msg_result.data or [])]

    detail = ConversationDetailOut(
        **conv_result.data,
        messages=messages,
    )
    return {"data": detail.model_dump(), "meta": {"count": 1}}


@router.delete("/chat/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: str,
    ctx: CurrentTenant,
    supabase: Annotated[Client, Depends(get_supabase)],
) -> dict:
    """
    Delete a conversation and all its messages (CASCADE on messages).
    Returns 404 if the conversation doesn't belong to this tenant.
    """
    # Verify ownership before deleting
    check = (
        supabase.table("conversations")
        .select("id")
        .eq("id", conversation_id)
        .eq("tenant_id", ctx.tenant_id)
        .maybeSingle()
        .execute()
    )
    if not check.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": "Gesprek niet gevonden", "code": "CONVERSATION_NOT_FOUND"},
        )

    supabase.table("conversations").delete().eq("id", conversation_id).execute()
    logger.info("Conversation %s deleted by tenant %s", conversation_id, ctx.tenant_id)

    return {"data": {"deleted": True}, "meta": {"count": 1}}
