# WBS 1A.7.1–1A.7.4 — Sync-engine: full-sync + delta-sync + fout-handling
import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional, Set

from supabase import Client

from core.encryption import decrypt_credentials
from extractors.base import Document, ExtractionError
from extractors.registry import ExtractorConfig, get_extractor
from ollama.client import OllamaClient
from rag.chunker import chunk_document
from rag.embedder import compute_content_hash, embed_chunks
from rag.normalizer import normalize_document
from sync.rate_limiter import RateLimiter, RateLimitExceeded

_EMBED_MODEL = "nomic-embed-text"
_MAX_RETRY_ATTEMPTS = 3


@dataclass
class SyncResult:
    tenant_id: str
    source_system: str
    records_verwerkt: int = 0
    records_nieuw: int = 0
    records_gewijzigd: int = 0
    records_ongewijzigd: int = 0
    fouten: int = 0
    errors: List[Dict] = field(default_factory=list)
    status: str = "voltooid"  # 'voltooid' | 'mislukt' | 'rate_limited'


# ── DB helpers ────────────────────────────────────────────────────

def _load_extractor_configs(supabase: Client, tenant_id: str) -> List[ExtractorConfig]:
    """Load and decrypt all enabled system configs for a tenant."""
    result = (
        supabase.table("klant_systeem_config")
        .select("*")
        .eq("tenant_id", tenant_id)
        .eq("enabled", True)
        .execute()
    )
    configs: List[ExtractorConfig] = []
    for row in result.data or []:
        try:
            creds = decrypt_credentials(row["credentials_encrypted"])
        except Exception:
            continue  # skip rows with decryption errors
        configs.append(
            ExtractorConfig(
                tenant_id=tenant_id,
                source_system=row["source_system"],
                credentials=creds,
                enabled=True,
                label=row.get("label"),
            )
        )
    return configs


def _load_existing_hashes(
    supabase: Client, tenant_id: str, source_system: str
) -> Dict[str, str]:
    """Return {content_hash: record_id} for all active chunks in this (tenant, source)."""
    result = (
        supabase.table("klant_systeem_documents")
        .select("content_hash,record_id")
        .eq("tenant_id", tenant_id)
        .eq("bron_systeem", source_system)
        .eq("actief", True)
        .execute()
    )
    return {row["content_hash"]: row["record_id"] for row in result.data or []}


def _load_existing_record_ids(
    supabase: Client, tenant_id: str, source_system: str
) -> Set[str]:
    """Return set of all record_ids currently active in the vector store."""
    result = (
        supabase.table("klant_systeem_documents")
        .select("record_id")
        .eq("tenant_id", tenant_id)
        .eq("bron_systeem", source_system)
        .eq("actief", True)
        .execute()
    )
    return {row["record_id"] for row in result.data or []}


def _upsert_chunks(
    supabase: Client,
    tenant_id: str,
    source_system: str,
    chunks_with_vectors,
) -> None:
    """Upsert embedded chunks into klant_systeem_documents."""
    rows = []
    for chunk, vector in chunks_with_vectors:
        content_hash = compute_content_hash(
            tenant_id, source_system, chunk.record_id, chunk.content
        )
        rows.append({
            "tenant_id": tenant_id,
            "bron_systeem": source_system,
            "record_id": chunk.record_id,
            "chunk_index": chunk.chunk_index,
            "title": chunk.title,
            "content": chunk.content,
            "content_hash": content_hash,
            "metadata": chunk.metadata,
            "embedding": vector,
            "actief": True,
            "gesynchroniseerd_op": datetime.now(timezone.utc).isoformat(),
        })

    if rows:
        supabase.table("klant_systeem_documents").upsert(
            rows,
            on_conflict="tenant_id,bron_systeem,record_id,chunk_index",
        ).execute()


def _soft_delete_removed(
    supabase: Client,
    tenant_id: str,
    source_system: str,
    current_record_ids: Set[str],
    fetched_record_ids: Set[str],
) -> int:
    """WBS 1A.5.6 — Mark records no longer in source as inactive."""
    removed = current_record_ids - fetched_record_ids
    if not removed:
        return 0
    supabase.table("klant_systeem_documents").update(
        {"actief": False, "gesynchroniseerd_op": datetime.now(timezone.utc).isoformat()}
    ).eq("tenant_id", tenant_id).eq("bron_systeem", source_system).in_(
        "record_id", list(removed)
    ).execute()
    return len(removed)


def _log_sync_run(
    supabase: Client,
    run_id: str,
    result: SyncResult,
    started_at: datetime,
) -> None:
    """Write final sync-run status to klant_sync_runs."""
    supabase.table("klant_sync_runs").update({
        "voltooid_op": datetime.now(timezone.utc).isoformat(),
        "records_verwerkt": result.records_verwerkt,
        "records_nieuw": result.records_nieuw,
        "records_gewijzigd": result.records_gewijzigd,
        "records_ongewijzigd": result.records_ongewijzigd,
        "fouten": result.fouten,
        "status": result.status,
        "foutmelding": result.errors[0]["message"] if result.errors else None,
    }).eq("id", run_id).execute()


def _log_sync_error(
    supabase: Client,
    run_id: str,
    tenant_id: str,
    source_system: str,
    record_id: str,
    message: str,
    pogingen: int = 1,
) -> None:
    """WBS 1A.7.4 — Log one failed record to klant_sync_errors."""
    supabase.table("klant_sync_errors").insert({
        "sync_run_id": run_id,
        "tenant_id": tenant_id,
        "bron_systeem": source_system,
        "record_id": record_id,
        "foutmelding": message,
        "pogingen": pogingen,
        "opgelost": False,
    }).execute()


# ── Core sync logic ───────────────────────────────────────────────

async def _sync_one_source(
    config: ExtractorConfig,
    supabase: Client,
    ollama: OllamaClient,
    rate_limiter: Optional[RateLimiter],
    since: Optional[datetime] = None,
) -> SyncResult:
    """Extract → normalise → chunk → embed → upsert one source system."""
    result = SyncResult(
        tenant_id=config.tenant_id,
        source_system=config.source_system,
    )
    run_id = str(uuid.uuid4())
    started_at = datetime.now(timezone.utc)

    # Open sync-run record
    supabase.table("klant_sync_runs").insert({
        "id": run_id,
        "tenant_id": config.tenant_id,
        "bron_systeem": config.source_system,
        "gestart_op": started_at.isoformat(),
        "status": "running",
    }).execute()

    try:
        extractor = get_extractor(config)

        # Check rate limit before starting
        if rate_limiter:
            try:
                rate_limiter.check_and_increment(
                    config.tenant_id, config.source_system, increment=0
                )
            except RateLimitExceeded as exc:
                result.status = "rate_limited"
                result.errors.append({"message": str(exc), "record_id": "_global"})
                _log_sync_run(supabase, run_id, result, started_at)
                return result

        # Extract
        if since:
            documents: List[Document] = await extractor.extract_delta(since)
        else:
            documents = await extractor.extract()

        # Load state from DB for deduplication + soft-delete
        existing_hashes = _load_existing_hashes(
            supabase, config.tenant_id, config.source_system
        )
        existing_record_ids = _load_existing_record_ids(
            supabase, config.tenant_id, config.source_system
        )
        fetched_record_ids: Set[str] = set()

        for doc in documents:
            try:
                # Rate-limit check (per document batch of ~1 req)
                if rate_limiter:
                    rate_limiter.check_and_increment(
                        config.tenant_id, config.source_system
                    )

                normalised = normalize_document(doc)
                chunks = chunk_document(normalised)
                fetched_record_ids.add(normalised.record_id)
                result.records_verwerkt += 1

                # Deduplication
                new_chunks = []
                for chunk in chunks:
                    h = compute_content_hash(
                        config.tenant_id,
                        config.source_system,
                        chunk.record_id,
                        chunk.content,
                    )
                    if h not in existing_hashes:
                        new_chunks.append(chunk)
                    else:
                        result.records_ongewijzigd += 1

                if not new_chunks:
                    continue

                # Embed and upsert
                embedded = await embed_chunks(new_chunks, ollama, _EMBED_MODEL)
                _upsert_chunks(
                    supabase, config.tenant_id, config.source_system, embedded
                )

                # Track new vs changed
                if doc.record_id in existing_record_ids:
                    result.records_gewijzigd += len(new_chunks)
                else:
                    result.records_nieuw += len(new_chunks)

            except RateLimitExceeded as exc:
                result.status = "rate_limited"
                result.errors.append({"message": str(exc), "record_id": doc.record_id})
                break
            except Exception as exc:
                result.fouten += 1
                err_msg = str(exc)[:500]
                result.errors.append({"message": err_msg, "record_id": doc.record_id})
                _log_sync_error(
                    supabase, run_id,
                    config.tenant_id, config.source_system,
                    doc.record_id, err_msg,
                )

        # Soft-delete records no longer in source (full-sync only)
        if since is None:
            _soft_delete_removed(
                supabase, config.tenant_id, config.source_system,
                existing_record_ids, fetched_record_ids,
            )

    except ExtractionError as exc:
        result.status = "mislukt"
        result.errors.append({"message": str(exc), "record_id": "_global"})
    except Exception as exc:
        result.status = "mislukt"
        result.errors.append({"message": str(exc)[:500], "record_id": "_global"})

    _log_sync_run(supabase, run_id, result, started_at)
    return result


# ── Public API ────────────────────────────────────────────────────

async def run_full_sync(
    tenant_id: str,
    supabase: Client,
    ollama: OllamaClient,
    source_system: Optional[str] = None,
    rate_limiter: Optional[RateLimiter] = None,
) -> List[SyncResult]:
    """Run a full sync for all (or one specific) source system of a tenant.

    Called by the n8n daily cron workflow (WBS 1A.7.1) and the manual trigger.
    """
    configs = _load_extractor_configs(supabase, tenant_id)
    if source_system:
        configs = [c for c in configs if c.source_system == source_system]

    results: List[SyncResult] = []
    for config in configs:
        result = await _sync_one_source(
            config, supabase, ollama, rate_limiter, since=None
        )
        results.append(result)
    return results


async def run_delta_sync(
    tenant_id: str,
    source_system: str,
    since: datetime,
    supabase: Client,
    ollama: OllamaClient,
    rate_limiter: Optional[RateLimiter] = None,
) -> SyncResult:
    """Run a delta sync for one source system since a given timestamp.

    Called by the n8n webhook workflow (WBS 1A.7.2) when Exact/AFAS sends
    a change notification.
    """
    configs = _load_extractor_configs(supabase, tenant_id)
    matching = [c for c in configs if c.source_system == source_system]
    if not matching:
        return SyncResult(
            tenant_id=tenant_id,
            source_system=source_system,
            status="mislukt",
            errors=[{"message": f"Geen configuratie voor {source_system}", "record_id": "_global"}],
        )
    return await _sync_one_source(
        matching[0], supabase, ollama, rate_limiter, since=since
    )
