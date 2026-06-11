import json
import logging
from typing import Annotated, AsyncGenerator, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from openai import AsyncOpenAI, OpenAIError
from pydantic import BaseModel, Field
from supabase import Client

from core.config import Settings, get_settings
from core.database import get_supabase
from core.tenant import CurrentTenant, TenantContext

router = APIRouter()
logger = logging.getLogger(__name__)

# Maximum messages sent as context to OpenAI (oldest dropped first)
_MAX_CONTEXT_MESSAGES = 40

# System prompt — injected as the first message in every completion
_SYSTEM_PROMPT = (
    "Je bent een behulpzame bedrijfsassistent voor AI ONE. "
    "Je helpt medewerkers met vragen, het opstellen van teksten, "
    "het analyseren van informatie en het automatiseren van taken. "
    "Antwoord altijd in het Nederlands, tenzij de gebruiker expliciet "
    "een andere taal vraagt. Wees bondig en professioneel."
)


# ── Request / response models ─────────────────────────────────────────────────

class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=8000)
    conversation_id: Optional[str] = None


# ── Helpers ────────────────────────────────────────────────────────────────────

def _get_openai_client(settings: Settings) -> AsyncOpenAI:
    if not settings.openai_api_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"error": "OpenAI niet geconfigureerd", "code": "OPENAI_NOT_CONFIGURED"},
        )
    return AsyncOpenAI(api_key=settings.openai_api_key)


def _ensure_conversation(
    supabase: Client,
    ctx: TenantContext,
    conversation_id: Optional[str],
    first_message: str,
) -> str:
    """
    Returns an existing conversation_id or creates a new one.
    Title is the first 60 characters of the first user message.
    """
    if conversation_id:
        result = (
            supabase.table("conversations")
            .select("id")
            .eq("id", conversation_id)
            .eq("tenant_id", ctx.tenant_id)
            .maybeSingle()
            .execute()
        )
        if not result.data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"error": "Gesprek niet gevonden", "code": "CONVERSATION_NOT_FOUND"},
            )
        return conversation_id

    title = first_message[:60] + ("…" if len(first_message) > 60 else "")
    result = (
        supabase.table("conversations")
        .insert({
            "tenant_id": ctx.tenant_id,
            "profile_id": ctx.user_id,
            "title": title,
        })
        .execute()
    )
    return result.data[0]["id"]


def _load_context(supabase: Client, conversation_id: str) -> list[dict]:
    """Loads the last _MAX_CONTEXT_MESSAGES messages for the conversation."""
    result = (
        supabase.table("messages")
        .select("role, content")
        .eq("conversation_id", conversation_id)
        .order("created_at", desc=False)
        .limit(_MAX_CONTEXT_MESSAGES)
        .execute()
    )
    return result.data or []


def _save_message(
    supabase: Client,
    conversation_id: str,
    tenant_id: str,
    role: str,
    content: str,
) -> None:
    supabase.table("messages").insert({
        "conversation_id": conversation_id,
        "tenant_id": tenant_id,
        "role": role,
        "content": content,
    }).execute()


async def _stream_completion(
    client: AsyncOpenAI,
    messages: list[dict],
    conversation_id: str,
    supabase: Client,
    tenant_id: str,
) -> AsyncGenerator[str, None]:
    """
    Streams GPT-4o response as SSE events.
    Saves the completed assistant message to the DB after streaming.
    """
    full_response: list[str] = []

    try:
        stream = await client.chat.completions.create(
            model="gpt-4o",
            messages=messages,  # type: ignore[arg-type]
            stream=True,
            max_tokens=2048,
            temperature=0.7,
        )

        async for chunk in stream:
            delta = chunk.choices[0].delta if chunk.choices else None
            if delta and delta.content:
                full_response.append(delta.content)
                payload = json.dumps({"type": "chunk", "content": delta.content})
                yield f"data: {payload}\n\n"

    except OpenAIError as exc:
        logger.error("OpenAI stream error: %s", exc)
        yield f"data: {json.dumps({'type': 'error', 'message': 'AI service fout'})}\n\n"
        return

    # Persist the complete assistant response
    if full_response:
        _save_message(
            supabase,
            conversation_id,
            tenant_id,
            "assistant",
            "".join(full_response),
        )

    yield f"data: {json.dumps({'type': 'done', 'conversation_id': conversation_id})}\n\n"


# ── Endpoint ──────────────────────────────────────────────────────────────────

@router.post("/chat/completions")
async def chat_completions(
    body: ChatRequest,
    ctx: CurrentTenant,
    settings: Annotated[Settings, Depends(get_settings)],
    supabase: Annotated[Client, Depends(get_supabase)],
) -> StreamingResponse:
    """
    Send a message and receive a streaming GPT-4o response.

    - Creates a new conversation if conversation_id is omitted.
    - Persists both the user message and assistant response.
    - Returns Server-Sent Events (text/event-stream).
    - Requires active or trialing subscription (enforced by CurrentTenant).
    """
    openai_client = _get_openai_client(settings)

    # 1. Resolve or create conversation
    conversation_id = _ensure_conversation(
        supabase, ctx, body.conversation_id, body.message
    )

    # 2. Persist user message
    _save_message(supabase, conversation_id, ctx.tenant_id, "user", body.message)

    # 3. Build context: system prompt + conversation history
    history = _load_context(supabase, conversation_id)
    messages: list[dict] = [{"role": "system", "content": _SYSTEM_PROMPT}] + history

    # 4. Stream GPT-4o response
    return StreamingResponse(
        _stream_completion(
            openai_client, messages, conversation_id, supabase, ctx.tenant_id
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",  # disables Nginx buffering
        },
    )
