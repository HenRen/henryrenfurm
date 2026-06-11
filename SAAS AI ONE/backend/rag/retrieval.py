# WBS 1A.6.2 + 1A.6.3 — Retrieval: cosine similarity + hybride retrieval
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from supabase import Client

from ollama.client import OllamaClient


@dataclass
class RetrievedChunk:
    """A chunk returned from vector search, ready for re-ranking or LLM."""
    id: str
    tenant_id: str
    bron_systeem: str
    record_id: str
    chunk_index: int
    title: str
    content: str
    metadata: Dict[str, Any]
    similarity: float


async def retrieve_klant_systeem(
    query: str,
    tenant_id: str,
    supabase: Client,
    ollama: OllamaClient,
    embed_model: str = "nomic-embed-text",
    top_k: int = 10,
    bron_filter: Optional[str] = None,
) -> List[RetrievedChunk]:
    """WBS 1A.6.2 — Pure vector similarity search.

    1. Embed the query with nomic-embed-text (local Ollama)
    2. Call match_klant_docs RPC (cosine similarity, filtered on tenant_id)
    3. Return top_k results as RetrievedChunk objects
    """
    query_vector = await ollama.embed(embed_model, query)

    result = supabase.rpc(
        "match_klant_docs",
        {
            "query_embedding": query_vector,
            "match_tenant_id": tenant_id,
            "match_count": top_k,
            "bron_filter": bron_filter,
        },
    ).execute()

    return [_row_to_chunk(row) for row in (result.data or [])]


async def retrieve_hybrid(
    query: str,
    tenant_id: str,
    supabase: Client,
    ollama: OllamaClient,
    embed_model: str = "nomic-embed-text",
    top_k: int = 10,
    bron_filter: Optional[str] = None,
    metadata_filter: Optional[Dict[str, Any]] = None,
) -> List[RetrievedChunk]:
    """WBS 1A.6.3 — Hybrid: vector similarity + JSONB metadata filter.

    Example metadata_filter: {"endpoint": "Factuur", "year": 2024}
    The filter is passed as the metadata_filter param of match_klant_docs,
    which uses the @> (contains) operator on the metadata JSONB column.
    """
    query_vector = await ollama.embed(embed_model, query)

    result = supabase.rpc(
        "match_klant_docs",
        {
            "query_embedding": query_vector,
            "match_tenant_id": tenant_id,
            "match_count": top_k,
            "bron_filter": bron_filter,
            "metadata_filter": metadata_filter,
        },
    ).execute()

    return [_row_to_chunk(row) for row in (result.data or [])]


def _row_to_chunk(row: Dict) -> RetrievedChunk:
    return RetrievedChunk(
        id=row["id"],
        tenant_id=row["tenant_id"],
        bron_systeem=row["bron_systeem"],
        record_id=row["record_id"],
        chunk_index=row.get("chunk_index", 0),
        title=row.get("title", ""),
        content=row["content"],
        metadata=row.get("metadata", {}),
        similarity=float(row.get("similarity", 0.0)),
    )
