# WBS 1A.12.2 — RAG-kwaliteitsmetrics: retrieval-score, latentie, chunk-count per query
"""
log_rag_metrics() — logt kwaliteitsmetrics na elke RAG-aanroep naar `rag_metrics` tabel.

Gevuld na elke aanroep van generate_klant_antwoord() of retrieve_multi_source().
Metrische gegevens:
  - query_mode ('documenten'|'klant_systemen'|'beide')
  - chunks_retrieved: totaal opgehaald
  - chunks_used: na reranking
  - top_similarity_score: hoogste cosine similarity van geretourneerde chunks
  - avg_similarity_score: gemiddelde cosine similarity
  - latency_ms: totale pipeline-latentie
  - provider_used: 'ollama' | 'openai'
  - answer_found: bool

Gebruikt als contextmanager voor latentie-meting:
    async with RagMetricsTimer(supabase, ...) as timer:
        result = await generate_klant_antwoord(...)
        timer.record(result)
"""
import logging
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import List, Optional

logger = logging.getLogger(__name__)


@dataclass
class RagQueryMetrics:
    """Verzamelde metrics voor één RAG-aanroep."""
    tenant_id: str
    query_mode: str
    chunks_retrieved: int = 0
    chunks_used: int = 0
    top_similarity_score: float = 0.0
    avg_similarity_score: float = 0.0
    latency_ms: int = 0
    provider_used: str = "unknown"
    answer_found: bool = False
    bron_systemen: List[str] = field(default_factory=list)


def log_rag_metrics(supabase, metrics: RagQueryMetrics) -> None:
    """
    Schrijft RAG-kwaliteitsmetrics naar rag_metrics tabel.
    Fire-and-forget: fouten worden gelogd maar niet doorgegeven.
    """
    try:
        supabase.table("rag_metrics").insert({
            "tenant_id": metrics.tenant_id,
            "query_mode": metrics.query_mode,
            "chunks_retrieved": metrics.chunks_retrieved,
            "chunks_used": metrics.chunks_used,
            "top_similarity_score": round(metrics.top_similarity_score, 4),
            "avg_similarity_score": round(metrics.avg_similarity_score, 4),
            "latency_ms": metrics.latency_ms,
            "provider_used": metrics.provider_used,
            "answer_found": metrics.answer_found,
            "bron_systemen": metrics.bron_systemen,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }).execute()
    except Exception as exc:
        logger.warning("RAG-metrics schrijven mislukt (niet kritiek): %s", exc)


class RagMetricsTimer:
    """
    Context manager voor automatische latentie-meting.

    Gebruik:
        timer = RagMetricsTimer(supabase, tenant_id="t-1", query_mode="beide")
        with timer:
            chunks = await retrieve_multi_source(...)
            timer.record_chunks(chunks)
        # metrics zijn automatisch geschreven na de with-block
    """

    def __init__(
        self,
        supabase,
        tenant_id: str,
        query_mode: str,
        provider_used: str = "unknown",
    ) -> None:
        self._supabase = supabase
        self._metrics = RagQueryMetrics(
            tenant_id=tenant_id,
            query_mode=query_mode,
            provider_used=provider_used,
        )
        self._start_time: Optional[float] = None

    def __enter__(self) -> "RagMetricsTimer":
        self._start_time = time.perf_counter()
        return self

    def __exit__(self, *args) -> None:
        if self._start_time is not None:
            elapsed = time.perf_counter() - self._start_time
            self._metrics.latency_ms = int(elapsed * 1000)
        log_rag_metrics(self._supabase, self._metrics)

    def record_chunks(self, chunks: list, used: int = 0) -> None:
        """Registreert chunk-counts en similarity-scores."""
        self._metrics.chunks_retrieved = len(chunks)
        self._metrics.chunks_used = used or len(chunks)

        similarities = [getattr(c, "similarity", 0.0) for c in chunks]
        if similarities:
            self._metrics.top_similarity_score = max(similarities)
            self._metrics.avg_similarity_score = sum(similarities) / len(similarities)

        bron_systemen = list({getattr(c, "bron_systeem", "unknown") for c in chunks})
        self._metrics.bron_systemen = bron_systemen

    def record_answer(self, found: bool) -> None:
        self._metrics.answer_found = found
