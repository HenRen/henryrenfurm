# WBS 1A.11.4 — Audit-log: elke RAG-query op klant-systemen gelogd (AVG art. 30)
"""
log_rag_query() — logt een RAG-aanvraag naar de klant_audit_log tabel.

Elke zoekopdracht op klant-systeem-data wordt gelogd t.b.v.:
  - AVG art. 30 verwerkingsregister
  - Beveiligingsaudit (wie vroeg wat op?)
  - Kwaliteitsmonitoring (welke vragen beantwoord/niet beantwoord?)

De query-tekst wordt NIET opgeslagen (AVG-minimalisatie).
Wel: tenant_id, user_id, timestamp, query_mode, sources_used, chunks_used.
"""
import logging
from datetime import datetime, timezone
from typing import List, Optional

from supabase import Client

logger = logging.getLogger(__name__)


def log_rag_query(
    supabase: Client,
    tenant_id: str,
    user_id: str,
    query_mode: str,
    sources_consulted: List[str],
    chunks_used: int,
    answer_found: bool,
    latency_ms: Optional[int] = None,
) -> None:
    """
    Logt een RAG-query naar klant_audit_log.
    Fire-and-forget: fouten worden alleen gelogd, nooit doorgegeven.

    Args:
        supabase        — Supabase client
        tenant_id       — tenant UUID
        user_id         — gebruiker UUID (uit JWT sub)
        query_mode      — 'documenten' | 'klant_systemen' | 'beide'
        sources_consulted — lijst van geraadpleegde bronsystemen
        chunks_used     — aantal chunks in het uiteindelijke antwoord
        answer_found    — True als er relevante bronnen gevonden zijn
        latency_ms      — totale latentie in milliseconden (optioneel)
    """
    try:
        supabase.table("klant_audit_log").insert({
            "tenant_id": tenant_id,
            "user_id": user_id,
            "query_mode": query_mode,
            "sources_consulted": sources_consulted,
            "chunks_used": chunks_used,
            "answer_found": answer_found,
            "latency_ms": latency_ms,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }).execute()
    except Exception as exc:
        # Nooit de gebruikerservaring verstoren door audit-log fouten
        logger.warning("Audit-log schrijven mislukt (niet kritiek): %s", exc)
