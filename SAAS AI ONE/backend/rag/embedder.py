# WBS 1A.5.3 + 1A.5.5 — Embedding (nomic-embed-text via Ollama) + deduplicatie
import hashlib
from typing import Dict, List, Optional, Tuple

from ollama.client import OllamaClient
from rag.chunker import Chunk


async def embed_chunks(
    chunks: List[Chunk],
    client: OllamaClient,
    model: str = "nomic-embed-text",
) -> List[Tuple[Chunk, List[float]]]:
    """Embed a list of Chunks using a local Ollama embedding model.

    Returns (chunk, vector) pairs. nomic-embed-text produces 768-dim vectors.
    """
    results: List[Tuple[Chunk, List[float]]] = []
    for chunk in chunks:
        vector = await client.embed(model, chunk.content)
        results.append((chunk, vector))
    return results


# WBS 1A.5.5 — Deduplicatie ────────────────────────────────────────────────

def compute_content_hash(
    tenant_id: str,
    source_system: str,
    record_id: str,
    content: str,
) -> str:
    """SHA-256 hash of (tenant_id + source_system + record_id + content).

    Used to detect unchanged records — if hash matches existing row, skip re-embedding.
    """
    raw = f"{tenant_id}|{source_system}|{record_id}|{content}"
    return hashlib.sha256(raw.encode()).hexdigest()


def filter_changed_chunks(
    chunks: List[Chunk],
    tenant_id: str,
    existing_hashes: Dict[str, str],
) -> Tuple[List[Chunk], List[str]]:
    """Separate chunks into (to_upsert, unchanged_record_ids).

    existing_hashes: {content_hash: record_id} from the DB.
    Returns chunks that need embedding (new or changed) and record_ids unchanged.
    """
    to_upsert: List[Chunk] = []
    unchanged: List[str] = []

    for chunk in chunks:
        h = compute_content_hash(
            tenant_id, chunk.source_system, chunk.record_id, chunk.content
        )
        if h not in existing_hashes:
            to_upsert.append(chunk)
        else:
            unchanged.append(chunk.record_id)

    return to_upsert, unchanged
