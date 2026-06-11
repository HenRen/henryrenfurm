# WBS 1A.10.2 — Multi-source retrieval: documenten + klant-systemen
"""
retrieve_multi_source() — haalt relevante chunks op uit BEIDE kennisbronnen:

  1. documents-tabel (Module 1 — kennisbank: PDF, Word, etc.)
  2. klant_systeem_documents-tabel (Module 1A — ERP/M365/SQL extractie)

Elke chunk krijgt een 'bron_type' label:
  - 'kennisbank'    → uit de documents tabel
  - systeem naam    → uit klant_systeem_documents (exact_online, afas, ...)

query_mode bepaalt welke bronnen bevraagd worden:
  - 'documenten'     → alleen kennisbank
  - 'klant_systemen' → alleen klant-systeem-documenten
  - 'beide'          → beide (resultaten samengevoegd + gesorteerd op score)
"""
from dataclasses import dataclass
from typing import List, Optional

from supabase import Client

from ollama.client import OllamaClient
from rag.retrieval import RetrievedChunk, retrieve_klant_systeem


@dataclass
class MultiSourceChunk:
    """Chunk met bron-type label voor gebruik in multi-source antwoorden."""
    content: str
    bron_systeem: str      # 'exact_online' | 'afas' | 'm365' | 'sql' | 'api' | 'kennisbank'
    bron_type: str         # 'klant_systeem' | 'kennisbank'
    record_id: str
    title: str
    similarity: float
    metadata: dict


def _retrieved_to_multi(chunk: RetrievedChunk, bron_type: str = "klant_systeem") -> MultiSourceChunk:
    return MultiSourceChunk(
        content=chunk.content,
        bron_systeem=chunk.bron_systeem,
        bron_type=bron_type,
        record_id=chunk.record_id,
        title=chunk.title,
        similarity=chunk.similarity,
        metadata=chunk.metadata,
    )


async def _retrieve_kennisbank(
    query: str,
    tenant_id: str,
    supabase: Client,
    ollama: OllamaClient,
    embed_model: str = "nomic-embed-text",
    top_k: int = 5,
) -> List[MultiSourceChunk]:
    """
    Haalt relevante chunks op uit de 'documents' tabel (Module 1 kennisbank).
    Gebruikt dezelfde match_documents RPC als de bestaande RAG-chain.
    """
    # Embed query
    try:
        query_vector = await ollama.embed(model=embed_model, text=query)
    except Exception:
        return []

    try:
        result = supabase.rpc(
            "match_documents",
            {
                "query_embedding": query_vector,
                "match_threshold": 0.5,
                "match_count": top_k,
                "p_tenant_id": tenant_id,
            },
        ).execute()

        chunks = []
        for row in (result.data or []):
            chunks.append(MultiSourceChunk(
                content=row.get("content", ""),
                bron_systeem="kennisbank",
                bron_type="kennisbank",
                record_id=row.get("id", ""),
                title=row.get("title", "Document"),
                similarity=row.get("similarity", 0.0),
                metadata=row.get("metadata", {}),
            ))
        return chunks
    except Exception:
        return []


async def retrieve_multi_source(
    query: str,
    tenant_id: str,
    supabase: Client,
    ollama: OllamaClient,
    query_mode: str = "documenten",
    embed_model: str = "nomic-embed-text",
    top_k_per_source: int = 5,
    bron_filter: Optional[str] = None,
    metadata_filter: Optional[dict] = None,
) -> List[MultiSourceChunk]:
    """
    Haalt chunks op uit één of beide kennisbronnen, afhankelijk van query_mode.

    Args:
        query_mode: 'documenten' | 'klant_systemen' | 'beide'
        top_k_per_source: aantal chunks per bron (totaal = 2x bij 'beide')
        bron_filter: filter op source_system voor klant-systemen
        metadata_filter: JSONB filter voor klant-systemen metadata

    Returns:
        Gesorteerde lijst van MultiSourceChunk (op similarity, hoogste eerst)
    """
    chunks: List[MultiSourceChunk] = []

    if query_mode in ("documenten", "beide"):
        kb_chunks = await _retrieve_kennisbank(
            query=query,
            tenant_id=tenant_id,
            supabase=supabase,
            ollama=ollama,
            embed_model=embed_model,
            top_k=top_k_per_source,
        )
        chunks.extend(kb_chunks)

    if query_mode in ("klant_systemen", "beide"):
        try:
            klant_chunks = await retrieve_klant_systeem(
                query=query,
                tenant_id=tenant_id,
                supabase=supabase,
                ollama=ollama,
                embed_model=embed_model,
                top_k=top_k_per_source,
                bron_filter=bron_filter,
                metadata_filter=metadata_filter,
            )
            chunks.extend([_retrieved_to_multi(c) for c in klant_chunks])
        except Exception:
            pass  # Klant-systemen optioneel — kennisbank-resultaten blijven geldig

    # Sorteer op similarity (hoogste score eerst)
    chunks.sort(key=lambda c: c.similarity, reverse=True)
    return chunks
