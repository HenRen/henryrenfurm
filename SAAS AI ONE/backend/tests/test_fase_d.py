# Tests voor WBS 1A Fase D — LLMProvider abstractor, multi-source, PII-filter, audit-log
import pytest
from unittest.mock import AsyncMock, MagicMock, patch


# ══════════════════════════════════════════════════════════════════════
# 1A.9 — LLMProvider abstractor
# ══════════════════════════════════════════════════════════════════════

# ── 1A.9.1 BaseLLMProvider ────────────────────────────────────────────

def test_base_provider_is_abstract():
    from llm.llm_provider import BaseLLMProvider
    with pytest.raises(TypeError):
        BaseLLMProvider()  # type: ignore


def test_llm_provider_error_stores_fields():
    from llm.llm_provider import LLMProviderError
    err = LLMProviderError("openai", "verbinding mislukt", retryable=False)
    assert err.provider == "openai"
    assert err.retryable is False
    assert "openai" in str(err)


# ── 1A.9.2 OpenAIProvider ─────────────────────────────────────────────

def test_openai_provider_raises_on_empty_key():
    from llm.llm_provider import LLMProviderError
    from llm.openai_provider import OpenAIProvider
    with pytest.raises(LLMProviderError, match="niet geconfigureerd"):
        OpenAIProvider(api_key="")


@pytest.mark.asyncio
async def test_openai_provider_complete_calls_api():
    from llm.openai_provider import OpenAIProvider
    from llm.llm_provider import CompletionMessage

    provider = OpenAIProvider(api_key="sk-test")

    mock_response = MagicMock()
    mock_response.choices = [MagicMock(message=MagicMock(content="Goed antwoord"))]

    with patch.object(provider._client.chat.completions, "create", new_callable=AsyncMock) as mock_create:
        mock_create.return_value = mock_response
        result = await provider.complete([
            CompletionMessage(role="user", content="Vraag")
        ])

    assert result == "Goed antwoord"
    mock_create.assert_called_once()


@pytest.mark.asyncio
async def test_openai_provider_embed_returns_vector():
    from llm.openai_provider import OpenAIProvider
    from llm.llm_provider import EmbedResult

    provider = OpenAIProvider(api_key="sk-test")

    mock_response = MagicMock()
    mock_response.data = [MagicMock(embedding=[0.1, 0.2, 0.3])]
    mock_response.usage = MagicMock(total_tokens=5)

    with patch.object(provider._client.embeddings, "create", new_callable=AsyncMock) as mock_create:
        mock_create.return_value = mock_response
        result = await provider.embed("test tekst")

    assert isinstance(result, EmbedResult)
    assert result.embedding == [0.1, 0.2, 0.3]
    assert result.token_count == 5


@pytest.mark.asyncio
async def test_openai_provider_health_returns_bool():
    from llm.openai_provider import OpenAIProvider

    provider = OpenAIProvider(api_key="sk-test")

    with patch.object(provider._client.models, "list", new_callable=AsyncMock):
        result = await provider.health()

    assert result is True


# ── 1A.9.3 OllamaProvider ────────────────────────────────────────────

@pytest.mark.asyncio
async def test_ollama_provider_complete_delegates_to_client():
    from llm.ollama_provider import OllamaProvider
    from llm.llm_provider import CompletionMessage

    mock_client = AsyncMock()
    mock_client.chat = AsyncMock(return_value="Ollama antwoord")

    provider = OllamaProvider(client=mock_client)
    result = await provider.complete([
        CompletionMessage(role="user", content="Vraag")
    ])

    assert result == "Ollama antwoord"
    mock_client.chat.assert_called_once()


@pytest.mark.asyncio
async def test_ollama_provider_embed_returns_embed_result():
    from llm.ollama_provider import OllamaProvider
    from llm.llm_provider import EmbedResult

    mock_client = AsyncMock()
    mock_client.embed = AsyncMock(return_value=[0.5, 0.6, 0.7])

    provider = OllamaProvider(client=mock_client)
    result = await provider.embed("tekst")

    assert isinstance(result, EmbedResult)
    assert result.embedding == [0.5, 0.6, 0.7]
    assert result.model == "nomic-embed-text"


@pytest.mark.asyncio
async def test_ollama_provider_health_true_when_ok():
    from llm.ollama_provider import OllamaProvider

    mock_client = AsyncMock()
    mock_client.health = AsyncMock(return_value={"status": "ok"})

    provider = OllamaProvider(client=mock_client)
    result = await provider.health()

    assert result is True


@pytest.mark.asyncio
async def test_ollama_provider_health_false_on_error():
    from llm.ollama_provider import OllamaProvider

    mock_client = AsyncMock()
    mock_client.health = AsyncMock(side_effect=Exception("verbinding geweigerd"))

    provider = OllamaProvider(client=mock_client)
    result = await provider.health()

    assert result is False


# ── 1A.9.4 provider_selector ──────────────────────────────────────────

def test_selector_sensitive_ollama_up_returns_ollama():
    from llm.provider_selector import select_provider, ClientPlan

    mock_client = MagicMock()
    choice = select_provider(
        openai_api_key="sk-test",
        ollama_client=mock_client,
        ollama_available=True,
        data_sensitive=True,
        client_plan=ClientPlan.PRO,
    )

    assert choice.provider_name == "ollama"
    assert "lokale" in choice.reason


def test_selector_sensitive_ollama_down_falls_back_to_openai():
    from llm.provider_selector import select_provider, ClientPlan

    choice = select_provider(
        openai_api_key="sk-test",
        ollama_client=None,
        ollama_available=False,
        data_sensitive=True,
        client_plan=ClientPlan.PRO,
    )

    assert choice.provider_name == "openai"
    assert "fallback" in choice.reason


def test_selector_starter_plan_no_ollama_uses_openai():
    from llm.provider_selector import select_provider, ClientPlan

    choice = select_provider(
        openai_api_key="sk-test",
        ollama_client=None,
        ollama_available=False,
        data_sensitive=False,
        client_plan=ClientPlan.STARTER,
    )

    assert choice.provider_name == "openai"


def test_selector_no_providers_raises():
    from llm.provider_selector import select_provider, ClientPlan
    from llm.llm_provider import LLMProviderError

    with pytest.raises(LLMProviderError):
        select_provider(
            openai_api_key="",
            ollama_client=None,
            ollama_available=False,
            data_sensitive=False,
            client_plan=ClientPlan.STARTER,
        )


# ══════════════════════════════════════════════════════════════════════
# 1A.11 — PII-filter
# ══════════════════════════════════════════════════════════════════════

def test_pii_filter_masks_email():
    from rag.pii_filter import PiiFilter

    pf = PiiFilter(use_spacy=False)
    result = pf.filter("Stuur dit naar jan.jansen@bedrijf.nl voor akkoord.")
    assert "<PII:EMAIL>" in result.filtered_text
    assert "jan.jansen@bedrijf.nl" not in result.filtered_text
    assert "EMAIL" in result.pii_found


def test_pii_filter_masks_iban():
    from rag.pii_filter import PiiFilter

    pf = PiiFilter(use_spacy=False)
    result = pf.filter("Rekeningnummer: NL91ABNA0417164300")
    assert "<PII:IBAN>" in result.filtered_text
    assert "NL91ABNA0417164300" not in result.filtered_text


def test_pii_filter_masks_postcode():
    from rag.pii_filter import PiiFilter

    pf = PiiFilter(use_spacy=False)
    result = pf.filter("Het kantoor staat aan Hoofdstraat 1, 1234 AB Amsterdam.")
    assert "<PII:POSTCODE>" in result.filtered_text


def test_pii_filter_no_pii_unchanged():
    from rag.pii_filter import PiiFilter

    pf = PiiFilter(use_spacy=False)
    text = "De omzet in Q1 2026 was 125.000 euro."
    result = pf.filter(text)
    assert result.filtered_text == text
    assert not result.has_pii


def test_pii_filter_empty_string():
    from rag.pii_filter import PiiFilter

    pf = PiiFilter(use_spacy=False)
    result = pf.filter("")
    assert result.filtered_text == ""
    assert result.original_length == 0


def test_filter_pii_convenience_function():
    from rag.pii_filter import filter_pii

    text = "Contact: info@voorbeeld.nl voor meer info."
    result = filter_pii(text)
    assert "<PII:EMAIL>" in result
    assert "info@voorbeeld.nl" not in result


# ══════════════════════════════════════════════════════════════════════
# 1A.10.3 — Bron-attributie
# ══════════════════════════════════════════════════════════════════════

def test_build_source_list_klant_before_kennisbank():
    from rag.attribution import build_source_list
    from rag.multi_source import MultiSourceChunk

    chunks = [
        MultiSourceChunk(content="x", bron_systeem="kennisbank", bron_type="kennisbank",
                         record_id="k1", title="KB doc", similarity=0.9, metadata={}),
        MultiSourceChunk(content="y", bron_systeem="exact_online", bron_type="klant_systeem",
                         record_id="e1", title="Factuur", similarity=0.85, metadata={}),
    ]

    sources = build_source_list(chunks)
    # klant_systeem entries first
    assert sources[0]["bron_type"] == "klant_systeem"
    assert sources[1]["bron_type"] == "kennisbank"


def test_build_source_list_deduplicates():
    from rag.attribution import build_source_list
    from rag.multi_source import MultiSourceChunk

    # Twee chunks van dezelfde bron (meerdere chunks per document)
    chunks = [
        MultiSourceChunk(content="deel 1", bron_systeem="exact_online", bron_type="klant_systeem",
                         record_id="e1", title="Factuur", similarity=0.9, metadata={}),
        MultiSourceChunk(content="deel 2", bron_systeem="exact_online", bron_type="klant_systeem",
                         record_id="e1", title="Factuur", similarity=0.8, metadata={}),
    ]

    sources = build_source_list(chunks)
    assert len(sources) == 1


def test_format_sources_for_prompt():
    from rag.attribution import format_sources_for_prompt
    from rag.multi_source import MultiSourceChunk

    chunks = [
        MultiSourceChunk(content="Omzet Q1: €125.000", bron_systeem="exact_online",
                         bron_type="klant_systeem", record_id="inv-001",
                         title="Factuur 2026-001", similarity=0.9, metadata={}),
    ]

    prompt_context = format_sources_for_prompt(chunks)
    assert "[Bron 1]" in prompt_context
    assert "Exact Online" in prompt_context
    assert "Omzet Q1" in prompt_context


# ══════════════════════════════════════════════════════════════════════
# 1A.11.4 — Audit-log
# ══════════════════════════════════════════════════════════════════════

def test_audit_log_inserts_without_raising():
    from rag.audit_log import log_rag_query

    mock_db = MagicMock()
    mock_db.table.return_value.insert.return_value.execute.return_value = MagicMock()

    # Moet geen exception gooien
    log_rag_query(
        supabase=mock_db,
        tenant_id="tenant-1",
        user_id="user-1",
        query_mode="beide",
        sources_consulted=["exact_online", "kennisbank"],
        chunks_used=3,
        answer_found=True,
        latency_ms=250,
    )

    mock_db.table.assert_called_once_with("klant_audit_log")


def test_audit_log_swallows_db_errors():
    from rag.audit_log import log_rag_query

    mock_db = MagicMock()
    mock_db.table.return_value.insert.return_value.execute.side_effect = Exception("DB fout")

    # Mag GEEN exception gooien — fire-and-forget
    log_rag_query(
        supabase=mock_db,
        tenant_id="t", user_id="u",
        query_mode="documenten",
        sources_consulted=[],
        chunks_used=0,
        answer_found=False,
    )
