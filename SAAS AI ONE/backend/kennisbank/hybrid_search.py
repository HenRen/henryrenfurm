# WBS 2.1.2 — Hybride zoekfunctie: vector similarity + FTS gecombineerd
"""
search_kennisbank() — gecombineerde zoekactie via Supabase RPC:
  1. Embed de zoekvraag via Ollama nomic-embed-text
  2. Roep search_knowledge_items() RPC aan (vector + FTS gewogen)
  3. Log de zoekopdracht in search_logs
  4. Geef KennisbankSearchResult-objecten terug

Weging standaard: 70% vector similarity + 30% FTS rank.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional
from uuid import UUID

logger = logging.getLogger(__name__)


@dataclass
class KennisbankSearchResult:
    id: str
    title: str
    slug: str
    body_plain: str          # first 300 chars als snippet
    tags: List[str]
    category_id: Optional[str]
    views: int
    version: int
    combined_score: float
    created_at: str
    updated_at: str


def _make_snippet(text: str, max_chars: int = 300) -> str:
    """Geeft de eerste `max_chars` tekens terug, afgeknipt op een woordgrens."""
    if len(text) <= max_chars:
        return text
    return text[:max_chars].rsplit(" ", 1)[0] + "…"


async def search_kennisbank(
    query: str,
    tenant_id: str,
    supabase,
    ollama,
    *,
    limit: int = 10,
    category_id: Optional[str] = None,
    tags: Optional[List[str]] = None,
    vector_weight: float = 0.7,
    fts_weight: float = 0.3,
    log_search: bool = True,
) -> List[KennisbankSearchResult]:
    """
    Hybride zoekactie in de kennisbank.

    Parameters
    ----------
    query           : zoektekst van de gebruiker
    tenant_id       : filtert strikt op tenant
    supabase        : Supabase client
    ollama          : OllamaClient voor embed()
    limit           : max aantal resultaten
    category_id     : optioneel filter op categorie
    tags            : optioneel filter op tags (AND)
    vector_weight   : aandeel vector similarity (0–1)
    fts_weight      : aandeel FTS rank (0–1)
    log_search      : schrijf naar search_logs (fire-and-forget)
    """
    # 1. Embed query
    try:
        embedding = await ollama.embed(query)
    except Exception as exc:
        logger.warning("Embedding mislukt, val terug op FTS-only: %s", exc)
        embedding = None

    # 2. RPC aanroep
    rpc_params: dict = {
        "p_tenant_id": tenant_id,
        "p_query_text": query,
        "p_limit": limit,
        "p_vector_weight": vector_weight if embedding else 0.0,
        "p_fts_weight": fts_weight if embedding else 1.0,
    }
    if embedding is not None:
        rpc_params["p_query_embedding"] = embedding
    else:
        # Fallback: geef nul-vector mee zodat RPC niet crasht
        rpc_params["p_query_embedding"] = [0.0] * 768

    if category_id:
        rpc_params["p_category_id"] = category_id
    if tags:
        rpc_params["p_tags"] = tags

    try:
        result = supabase.rpc("search_knowledge_items", rpc_params).execute()
        rows = result.data or []
    except Exception as exc:
        logger.error("search_knowledge_items RPC fout: %s", exc)
        rows = []

    # 3. Log zoekactie (fire-and-forget)
    if log_search:
        _log_search(supabase, tenant_id=tenant_id, query=query,
                    result_count=len(rows), tags=tags, category_id=category_id)

    # 4. Converteer naar dataclasses
    return [
        KennisbankSearchResult(
            id=row["id"],
            title=row["title"],
            slug=row["slug"],
            body_plain=_make_snippet(row.get("body_plain", "")),
            tags=row.get("tags", []),
            category_id=row.get("category_id"),
            views=row.get("views", 0),
            version=row.get("version", 1),
            combined_score=round(float(row.get("combined_score", 0)), 4),
            created_at=row.get("created_at", ""),
            updated_at=row.get("updated_at", ""),
        )
        for row in rows
    ]


def _log_search(supabase, *, tenant_id: str, query: str, result_count: int,
                tags: Optional[List[str]], category_id: Optional[str]) -> None:
    """Fire-and-forget: schrijf zoekopdracht naar search_logs."""
    try:
        supabase.table("search_logs").insert({
            "tenant_id": tenant_id,
            "query": query[:500],       # max 500 chars
            "result_count": result_count,
            "tags_filter": tags,
            "category_id": category_id,
        }).execute()
    except Exception as exc:
        logger.debug("search_logs schrijven mislukt (niet kritiek): %s", exc)
