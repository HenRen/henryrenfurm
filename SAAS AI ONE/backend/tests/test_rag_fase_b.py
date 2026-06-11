# Tests voor WBS 1A Fase B — extractors, pipeline, retrieval, reranker, chain
import json
from datetime import datetime
from typing import List
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from extractors.base import Document, ExtractionError
from extractors.registry import get_extractor, ExtractorConfig, list_supported_systems
from rag.normalizer import normalize_document
from rag.chunker import chunk_document, Chunk
from rag.embedder import compute_content_hash, filter_changed_chunks
from rag.model_router import select_model, TaskType, ClientPlan
from rag.retrieval import RetrievedChunk, _row_to_chunk
from rag.reranker import rerank
from rag.chain import generate_klant_antwoord, _format_context, _extract_sources


# ── Document dataclass ────────────────────────────────────────────

def test_document_raises_on_empty_content():
    with pytest.raises(ValueError, match="content"):
        Document(content="", source_system="sql", record_id="1")


def test_document_raises_on_empty_record_id():
    with pytest.raises(ValueError, match="record_id"):
        Document(content="test", source_system="sql", record_id="")


def test_document_ok():
    doc = Document(content="Naam: ACME", source_system="exact_online", record_id="ord-001")
    assert doc.source_system == "exact_online"
    assert doc.record_id == "ord-001"


# ── Normalizer ────────────────────────────────────────────────────

def test_normalize_strips_whitespace():
    doc = Document(content="  Hallo   wereld  ", source_system="sql", record_id="1")
    normalised = normalize_document(doc)
    # Outer whitespace stripped; inline spaces preserved
    assert normalised.content == "Hallo   wereld"


def test_normalize_collapses_multiple_newlines():
    doc = Document(content="regel1\n\n\n\nregel2", source_system="sql", record_id="1")
    normalised = normalize_document(doc)
    assert normalised.content == "regel1\n\nregel2"


def test_normalize_removes_control_chars():
    doc = Document(content="Goed\x00\x01\x07bericht", source_system="sql", record_id="1")
    normalised = normalize_document(doc)
    assert "\x00" not in normalised.content
    assert "Goedbericht" in normalised.content


def test_normalize_caps_at_max_length():
    long_content = "x" * 40_000
    doc = Document(content=long_content, source_system="sql", record_id="1")
    normalised = normalize_document(doc)
    assert len(normalised.content) <= 32_000


def test_normalize_derives_title_from_content():
    doc = Document(content="Omschrijving: factuur Q3\nBedrag: 5000", source_system="exact_online", record_id="1")
    normalised = normalize_document(doc)
    assert normalised.title != ""


# ── Chunker ───────────────────────────────────────────────────────

def test_chunk_short_erp_record_single_chunk():
    doc = Document(
        content="OrderID: 001\nKlant: ACME\nBedrag: 1000",
        source_system="exact_online",
        record_id="ord-001",
        title="Order 001",
    )
    chunks = chunk_document(doc)
    assert len(chunks) >= 1
    assert chunks[0].record_id == "ord-001"
    assert chunks[0].source_system == "exact_online"


def test_chunk_long_email_multiple_chunks():
    long_text = "Paragraaf inhoud. " * 200  # well over 512 tokens
    doc = Document(
        content=long_text,
        source_system="m365",
        record_id="email-001",
        title="Test e-mail",
    )
    chunks = chunk_document(doc)
    assert len(chunks) > 1
    # All chunks reference same record
    assert all(c.record_id == "email-001" for c in chunks)
    # Chunk indices are sequential
    assert [c.chunk_index for c in chunks] == list(range(len(chunks)))


# ── Embedder (deduplicatie) ───────────────────────────────────────

def test_content_hash_deterministic():
    h1 = compute_content_hash("tenant-1", "exact_online", "ord-001", "content here")
    h2 = compute_content_hash("tenant-1", "exact_online", "ord-001", "content here")
    assert h1 == h2


def test_content_hash_differs_on_content_change():
    h1 = compute_content_hash("t", "s", "r", "original")
    h2 = compute_content_hash("t", "s", "r", "modified")
    assert h1 != h2


def test_filter_changed_chunks_separates_correctly():
    chunk_a = Chunk(content="aaa", source_system="sql", record_id="r1", chunk_index=0)
    chunk_b = Chunk(content="bbb", source_system="sql", record_id="r2", chunk_index=0)

    # Hash for chunk_a already in DB → unchanged
    existing_hash = compute_content_hash("t1", "sql", "r1", "aaa")
    existing_hashes = {existing_hash: "r1"}

    to_upsert, unchanged = filter_changed_chunks([chunk_a, chunk_b], "t1", existing_hashes)
    assert chunk_b in to_upsert
    assert chunk_a not in to_upsert
    assert "r1" in unchanged


# ── Model-router ──────────────────────────────────────────────────

def test_embed_task_uses_ollama_when_available():
    choice = select_model(TaskType.EMBED, ollama_available=True)
    assert choice.provider == "ollama"
    assert choice.embed_model == "nomic-embed-text"


def test_embed_task_falls_back_to_openai_when_ollama_down():
    choice = select_model(TaskType.EMBED, ollama_available=False)
    assert choice.provider == "openai"


def test_sensitive_data_uses_ollama():
    choice = select_model(TaskType.CHAT_FAST, data_sensitive=True, ollama_available=True)
    assert choice.provider == "ollama"


def test_pro_plan_nonsensitive_uses_openai():
    choice = select_model(
        TaskType.CHAT_ACCURATE,
        plan=ClientPlan.PRO,
        data_sensitive=False,
        ollama_available=True,
    )
    assert choice.provider == "openai"


# ── Registry ─────────────────────────────────────────────────────

def test_list_supported_systems():
    systems = list_supported_systems()
    assert "exact_online" in systems
    assert "afas" in systems
    assert "m365" in systems
    assert "sql" in systems
    assert "api" in systems


def test_get_extractor_unknown_system():
    config = ExtractorConfig(tenant_id="t", source_system="nonexistent", credentials={})
    with pytest.raises(KeyError):
        get_extractor(config)


def test_get_extractor_exact():
    config = ExtractorConfig(tenant_id="t", source_system="exact_online", credentials={})
    extractor = get_extractor(config)
    assert extractor.source_system == "exact_online"


# ── Retrieval helpers ─────────────────────────────────────────────

def test_row_to_chunk_maps_fields():
    row = {
        "id": "uuid-1",
        "tenant_id": "tenant-1",
        "bron_systeem": "exact_online",
        "record_id": "ord-001",
        "chunk_index": 0,
        "title": "Order 001",
        "content": "OrderID: 001\nBedrag: 5000",
        "metadata": {"endpoint": "Verkooporder"},
        "similarity": 0.87,
    }
    chunk = _row_to_chunk(row)
    assert chunk.similarity == pytest.approx(0.87)
    assert chunk.bron_systeem == "exact_online"


# ── Reranker ─────────────────────────────────────────────────────

def _make_chunks(similarities: List[float]) -> List[RetrievedChunk]:
    return [
        RetrievedChunk(
            id=str(i), tenant_id="t", bron_systeem="sql",
            record_id=f"r{i}", chunk_index=0,
            title=f"Title {i}", content=f"Content {i}",
            metadata={}, similarity=s,
        )
        for i, s in enumerate(similarities)
    ]


def test_rerank_fallback_sorts_by_similarity():
    chunks = _make_chunks([0.5, 0.9, 0.7])
    result = rerank("test query", chunks, top_n=2)
    assert len(result) == 2
    # Should return highest similarity first
    assert result[0].similarity >= result[1].similarity


def test_rerank_returns_top_n():
    chunks = _make_chunks([0.8, 0.6, 0.7, 0.9, 0.5])
    result = rerank("query", chunks, top_n=3)
    assert len(result) == 3


def test_rerank_empty_input():
    result = rerank("query", [], top_n=3)
    assert result == []


# ── RAG chain ─────────────────────────────────────────────────────

def _make_retrieved_chunk(content: str, record_id: str = "r1") -> RetrievedChunk:
    return RetrievedChunk(
        id="uuid", tenant_id="t", bron_systeem="exact_online",
        record_id=record_id, chunk_index=0,
        title=f"Title {record_id}", content=content,
        metadata={}, similarity=0.9,
    )


def test_format_context_includes_source_label():
    chunks = [_make_retrieved_chunk("Bedrag: 5000", "ord-001")]
    ctx = _format_context(chunks)
    assert "Exact Online" in ctx
    assert "ord-001" in ctx
    assert "Bedrag: 5000" in ctx


def test_extract_sources_deduplicates():
    chunks = [
        _make_retrieved_chunk("chunk 1", "ord-001"),
        _make_retrieved_chunk("chunk 2", "ord-001"),  # same record_id
        _make_retrieved_chunk("chunk 3", "ord-002"),
    ]
    sources = _extract_sources(chunks)
    assert len(sources) == 2


@pytest.mark.asyncio
async def test_generate_klant_antwoord_no_results():
    """When retrieval returns nothing, chain returns a clear empty-result message."""
    mock_supabase = MagicMock()
    mock_supabase.rpc.return_value.execute.return_value = MagicMock(data=[])
    mock_ollama = MagicMock()
    mock_ollama.embed = AsyncMock(return_value=[0.1] * 768)

    result = await generate_klant_antwoord(
        query="Wat is het saldo van klant ABC?",
        tenant_id="tenant-1",
        supabase=mock_supabase,
        ollama=mock_ollama,
    )
    assert result.chunks_used == 0
    assert "geen" in result.answer.lower()
    assert result.sources == []


@pytest.mark.asyncio
async def test_generate_klant_antwoord_with_results():
    """Full pipeline returns an answer with sources when chunks are retrieved."""
    mock_rows = [
        {
            "id": "uuid-1", "tenant_id": "t", "bron_systeem": "exact_online",
            "record_id": "ord-001", "chunk_index": 0,
            "title": "Order 001", "content": "KlantNaam: ACME\nBedrag: 5000",
            "metadata": {}, "similarity": 0.92,
        }
    ]
    mock_supabase = MagicMock()
    mock_supabase.rpc.return_value.execute.return_value = MagicMock(data=mock_rows)

    mock_ollama = MagicMock()
    mock_ollama.embed = AsyncMock(return_value=[0.1] * 768)
    mock_ollama.chat = AsyncMock(return_value="ACME heeft een openstaand bedrag van €5000.")

    result = await generate_klant_antwoord(
        query="Wat is het bedrag voor ACME?",
        tenant_id="tenant-1",
        supabase=mock_supabase,
        ollama=mock_ollama,
    )
    assert result.chunks_used == 1
    assert "5000" in result.answer or "ACME" in result.answer
    assert result.sources[0]["bron_systeem"] == "exact_online"
