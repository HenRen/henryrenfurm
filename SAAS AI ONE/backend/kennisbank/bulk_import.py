# WBS 2.2.2 — Bulkimport: Excel/CSV → Kennisbank ingestion pipeline
"""
bulk_import_csv() / bulk_import_excel()

Verwerkt een CSV of Excel-bestand met kennisbankartikelen:
  - Kolommen: title (vereist), body, tags (kommagescheiden), category_slug, status
  - Auto-slugging vanuit titel (NL unicode → ascii)
  - Auto-tagging als tags-kolom leeg (via LLM-provider indien meegegeven)
  - Embedding via Ollama
  - Upsert in knowledge_items (op tenant_id + slug)
  - Versielogboek via knowledge_item_versions

Geeft BulkImportResult terug met counts + foutberichten.
"""
from __future__ import annotations

import csv
import io
import logging
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class BulkImportResult:
    total: int = 0
    created: int = 0
    updated: int = 0
    skipped: int = 0
    errors: List[str] = field(default_factory=list)


def _slugify(text: str) -> str:
    """Zet Nederlandse tekst om naar URL-veilige slug."""
    text = unicodedata.normalize("NFD", text)
    text = text.encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^a-z0-9]+", "-", text.lower())
    return text.strip("-")[:100]


def _strip_html(html: str) -> str:
    """Verwijdert HTML-tags voor body_plain."""
    return re.sub(r"<[^>]+>", " ", html).strip()


async def _upsert_item(
    supabase,
    ollama,
    provider,
    *,
    tenant_id: str,
    author_id: Optional[str],
    row: Dict[str, str],
) -> str:
    """
    Voegt een artikel in of werkt het bij.
    Geeft 'created' | 'updated' | 'skipped' terug.
    """
    title = row.get("title", "").strip()
    if not title:
        raise ValueError("Kolom 'title' is leeg of ontbreekt")

    body = row.get("body", "").strip()
    body_plain = _strip_html(body)
    slug = row.get("slug", "") or _slugify(title)
    status = row.get("status", "concept")
    if status not in ("concept", "gepubliceerd", "gearchiveerd"):
        status = "concept"

    raw_tags = row.get("tags", "")
    tags = [t.strip().lower() for t in raw_tags.split(",") if t.strip()]

    # Auto-tagging als leeg en provider beschikbaar
    if not tags and provider is not None and body_plain:
        try:
            from kennisbank.auto_tagger import generate_tags
            tags = await generate_tags(title, body_plain, provider)
        except Exception as exc:
            logger.debug("Auto-tagging bulkimport mislukt: %s", exc)

    # Category-id opzoeken via slug
    category_id = None
    category_slug = row.get("category_slug", "").strip()
    if category_slug:
        try:
            cat_result = (
                supabase.table("knowledge_categories")
                .select("id")
                .eq("tenant_id", tenant_id)
                .eq("slug", category_slug)
                .single()
                .execute()
            )
            if cat_result.data:
                category_id = cat_result.data["id"]
        except Exception:
            pass

    # Embedding
    embedding = None
    if ollama and body_plain:
        try:
            embedding = await ollama.embed(body_plain[:2000])
        except Exception as exc:
            logger.debug("Embedding bulkimport mislukt: %s", exc)

    now = datetime.now(timezone.utc).isoformat()

    # Controleer of slug al bestaat
    try:
        existing = (
            supabase.table("knowledge_items")
            .select("id, version")
            .eq("tenant_id", tenant_id)
            .eq("slug", slug)
            .execute()
        )
    except Exception as exc:
        raise RuntimeError(f"DB-fout bij slug-check: {exc}") from exc

    record = {
        "tenant_id": tenant_id,
        "title": title,
        "slug": slug,
        "body": body,
        "body_plain": body_plain,
        "status": status,
        "tags": tags,
        "author_id": author_id,
        "updated_at": now,
    }
    if category_id:
        record["category_id"] = category_id
    if embedding is not None:
        record["embedding"] = embedding

    if existing.data:
        item = existing.data[0]
        new_version = item["version"] + 1
        record["version"] = new_version

        # Sla huidige versie op in versiegeschiedenis
        try:
            current = (
                supabase.table("knowledge_items")
                .select("title,body,tags,status")
                .eq("id", item["id"])
                .single()
                .execute()
            )
            if current.data:
                supabase.table("knowledge_item_versions").insert({
                    "item_id": item["id"],
                    "tenant_id": tenant_id,
                    "version": item["version"],
                    "title": current.data["title"],
                    "body": current.data["body"],
                    "tags": current.data["tags"],
                    "status": current.data["status"],
                    "author_id": author_id,
                    "created_at": now,
                }).execute()
        except Exception as exc:
            logger.debug("Versiegeschiedenis opslaan mislukt: %s", exc)

        supabase.table("knowledge_items").update(record).eq("id", item["id"]).execute()
        return "updated"
    else:
        record["created_at"] = now
        supabase.table("knowledge_items").insert(record).execute()
        return "created"


async def bulk_import_csv(
    csv_content: str | bytes,
    tenant_id: str,
    supabase,
    ollama=None,
    provider=None,
    author_id: Optional[str] = None,
) -> BulkImportResult:
    """
    Verwerkt een CSV-bestand als tekst of bytes.
    Verwachte kolommen: title, body, tags, category_slug, status, slug.
    """
    if isinstance(csv_content, bytes):
        csv_content = csv_content.decode("utf-8-sig")  # BOM-safe

    result = BulkImportResult()
    reader = csv.DictReader(io.StringIO(csv_content))

    for i, row in enumerate(reader, start=1):
        result.total += 1
        try:
            outcome = await _upsert_item(
                supabase, ollama, provider,
                tenant_id=tenant_id, author_id=author_id, row=row,
            )
            if outcome == "created":
                result.created += 1
            elif outcome == "updated":
                result.updated += 1
        except Exception as exc:
            result.errors.append(f"Rij {i}: {exc}")
            result.skipped += 1

    return result


async def bulk_import_excel(
    excel_bytes: bytes,
    tenant_id: str,
    supabase,
    ollama=None,
    provider=None,
    author_id: Optional[str] = None,
) -> BulkImportResult:
    """
    Verwerkt een Excel-bestand (.xlsx).
    Vereist openpyxl (pip install openpyxl).
    """
    try:
        import openpyxl
    except ImportError:
        return BulkImportResult(
            total=0, errors=["openpyxl niet geïnstalleerd: pip install openpyxl"]
        )

    result = BulkImportResult()
    wb = openpyxl.load_workbook(io.BytesIO(excel_bytes), read_only=True, data_only=True)
    ws = wb.active

    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return result

    headers = [str(h).strip().lower() if h else "" for h in rows[0]]

    for i, raw_row in enumerate(rows[1:], start=2):
        result.total += 1
        row = {headers[j]: (str(v).strip() if v is not None else "") for j, v in enumerate(raw_row)}
        try:
            outcome = await _upsert_item(
                supabase, ollama, provider,
                tenant_id=tenant_id, author_id=author_id, row=row,
            )
            if outcome == "created":
                result.created += 1
            elif outcome == "updated":
                result.updated += 1
        except Exception as exc:
            result.errors.append(f"Rij {i}: {exc}")
            result.skipped += 1

    return result
