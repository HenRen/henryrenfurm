# WBS 1A.6.5 + 1A.6.6 — RAG-chain voor klant-systemen + hallucination-guard
import json
from dataclasses import dataclass
from typing import List, Optional

from supabase import Client

from ollama.client import OllamaClient
from rag.retrieval import RetrievedChunk, retrieve_hybrid
from rag.reranker import rerank

_SYSTEM_PROMPT = """Je bent een professionele bedrijfsassistent die vragen beantwoordt
op basis van interne bedrijfsgegevens. Je krijgt relevante gegevensfragmenten
(bronnen) en een vraag van een medewerker.

BELANGRIJK — hallucination-guard:
- Gebruik ALLEEN informatie die letterlijk in de aangeleverde bronnen staat
- Als het antwoord niet in de bronnen staat, zeg dat dan eerlijk:
  "Ik heb geen informatie hierover gevonden in de beschikbare systemen."
- Speculeer niet over gegevens die niet zijn aangeleverd
- Vermeld bij elk feit de bron (systeem + record-ID) aan het einde van je antwoord

Antwoord in het Nederlands. Wees beknopt maar volledig."""

_SOURCE_LABEL_MAP = {
    "exact_online": "Exact Online",
    "afas": "AFAS",
    "m365": "Microsoft 365",
    "sql": "SQL-database",
    "api": "Externe API",
}


@dataclass
class RAGResponse:
    """Structured response from the RAG chain."""
    answer: str
    sources: List[dict]   # [{"system": "Exact Online", "record_id": "...", "title": "..."}]
    chunks_used: int


def _format_context(chunks: List[RetrievedChunk]) -> str:
    """Format chunks as numbered context blocks for the LLM."""
    parts = []
    for i, chunk in enumerate(chunks, 1):
        system_label = _SOURCE_LABEL_MAP.get(chunk.bron_systeem, chunk.bron_systeem)
        parts.append(
            f"[Bron {i}] {system_label} | {chunk.title} (ID: {chunk.record_id})\n"
            f"{chunk.content}"
        )
    return "\n\n---\n\n".join(parts)


def _extract_sources(chunks: List[RetrievedChunk]) -> List[dict]:
    seen = set()
    sources = []
    for chunk in chunks:
        key = (chunk.bron_systeem, chunk.record_id)
        if key not in seen:
            seen.add(key)
            sources.append({
                "system": _SOURCE_LABEL_MAP.get(chunk.bron_systeem, chunk.bron_systeem),
                "bron_systeem": chunk.bron_systeem,
                "record_id": chunk.record_id,
                "title": chunk.title,
            })
    return sources


async def generate_klant_antwoord(
    query: str,
    tenant_id: str,
    supabase: Client,
    ollama: OllamaClient,
    llm_model: str = "llama3.2:8b",
    embed_model: str = "nomic-embed-text",
    bron_filter: Optional[str] = None,
    metadata_filter: Optional[dict] = None,
    top_k: int = 10,
    top_n_after_rerank: int = 3,
) -> RAGResponse:
    """Full RAG pipeline: retrieve → rerank → generate.

    1. Retrieve top_k chunks via hybrid vector search
    2. Rerank to top_n_after_rerank (cross-encoder or similarity fallback)
    3. Format context + hallucination-guard system prompt
    4. Generate answer with Ollama LLM
    5. Return structured RAGResponse with answer + source attribution
    """
    # Step 1: Retrieve
    chunks = await retrieve_hybrid(
        query=query,
        tenant_id=tenant_id,
        supabase=supabase,
        ollama=ollama,
        embed_model=embed_model,
        top_k=top_k,
        bron_filter=bron_filter,
        metadata_filter=metadata_filter,
    )

    if not chunks:
        return RAGResponse(
            answer="Ik heb geen relevante informatie gevonden in de gekoppelde systemen voor deze vraag.",
            sources=[],
            chunks_used=0,
        )

    # Step 2: Rerank
    top_chunks = rerank(query, chunks, top_n=top_n_after_rerank)

    # Step 3: Build prompt
    context = _format_context(top_chunks)
    user_message = f"Brongegevens:\n\n{context}\n\n---\n\nVraag: {query}"

    # Step 4: Generate
    answer = await ollama.chat(
        model=llm_model,
        messages=[
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": user_message},
        ],
        temperature=0.1,  # low temperature for factual answers
    )

    # Step 5: Return
    return RAGResponse(
        answer=answer,
        sources=_extract_sources(top_chunks),
        chunks_used=len(top_chunks),
    )
