# WBS 1A Fase E — Monitoring & DoD: tests
"""
Dekt:
  1A.12.1  OllamaMetricsCollector.collect_once() → schrijft naar Supabase
  1A.12.2  RagMetricsTimer context manager → latentie + chunks registreren
  1A.12.3  Admin API endpoints GET /admin/ollama/metrics, /rag/metrics, /rag/summary, /sync/status
  1A.13.2  Provider-switch test: Ollama down → automatisch OpenAI fallback
  1A.13.3  RLS-isolatietest: tenant A ziet nooit chunks van tenant B (hard vereiste)
"""

import asyncio
import time
from typing import AsyncGenerator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

# ── App imports ──────────────────────────────────────────────────────────────
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from main import app
from core.tenant import TenantContext
from core.database import get_supabase
from api.chat import get_llm_provider
from core.tenant import get_current_tenant
from monitoring.ollama_metrics import OllamaMetricsCollector
from monitoring.rag_metrics import RagMetricsTimer, RagQueryMetrics, log_rag_metrics
from llm.provider_selector import select_provider, ClientPlan
from llm.llm_provider import LLMProviderError

# ── Fixtures ─────────────────────────────────────────────────────────────────

ADMIN_CTX = TenantContext(
    user_id="user-admin-1",
    email="admin@example.com",
    tenant_id="admin-tenant-1",
    tenant_slug="admin-tenant",
    stripe_status="active",
    role="admin",
)

USER_CTX = TenantContext(
    user_id="user-regular-1",
    email="user@example.com",
    tenant_id="user-tenant-1",
    tenant_slug="user-tenant",
    stripe_status="active",
    role="user",
)


@pytest.fixture(autouse=True)
def _clear_overrides():
    yield
    app.dependency_overrides.clear()


def _admin_client(supabase=None):
    if supabase is None:
        supabase = MagicMock()
    app.dependency_overrides[get_supabase] = lambda: supabase
    app.dependency_overrides[get_current_tenant] = lambda: ADMIN_CTX
    return TestClient(app, raise_server_exceptions=False)


def _user_client(supabase=None):
    if supabase is None:
        supabase = MagicMock()
    app.dependency_overrides[get_supabase] = lambda: supabase
    app.dependency_overrides[get_current_tenant] = lambda: USER_CTX
    return TestClient(app, raise_server_exceptions=False)


# ═══════════════════════════════════════════════════════════════════════════════
# 1A.12.1 — OllamaMetricsCollector
# ═══════════════════════════════════════════════════════════════════════════════

class TestOllamaMetricsCollector:

    @pytest.mark.asyncio
    async def test_collect_once_writes_to_supabase(self):
        """collect_once() schrijft een record naar Supabase `ollama_metrics`."""
        mock_supabase = MagicMock()
        mock_table = MagicMock()
        mock_supabase.table.return_value = mock_table
        mock_table.insert.return_value = mock_table
        mock_table.execute.return_value = MagicMock(data=[])

        mock_ollama = MagicMock()
        mock_ollama.health = AsyncMock(return_value={"status": "ok", "models": {"models": [{"name": "llama3.2"}]}})

        collector = OllamaMetricsCollector(mock_supabase, mock_ollama)

        with patch("monitoring.ollama_metrics._collect_host_metrics", return_value={
            "cpu_percent": 12.5,
            "ram_total_gb": 16.0,
            "ram_used_gb": 8.0,
            "ram_percent": 50.0,
            "vram_used_mb": None,
        }):
            record = await collector.collect_once()

        mock_supabase.table.assert_called_with("ollama_metrics")
        mock_table.insert.assert_called_once()
        inserted = mock_table.insert.call_args[0][0]
        assert inserted["ollama_ok"] is True
        assert "llama3.2" in inserted["active_models"]
        assert "cpu_percent" in inserted

    @pytest.mark.asyncio
    async def test_collect_once_handles_ollama_down(self):
        """collect_once() zet ollama_ok=False als Ollama niet bereikbaar is."""
        mock_supabase = MagicMock()
        mock_table = MagicMock()
        mock_supabase.table.return_value = mock_table
        mock_table.insert.return_value = mock_table
        mock_table.execute.return_value = MagicMock(data=[])

        mock_ollama = MagicMock()
        mock_ollama.health = AsyncMock(side_effect=ConnectionError("Ollama unreachable"))

        collector = OllamaMetricsCollector(mock_supabase, mock_ollama)

        with patch("monitoring.ollama_metrics._collect_host_metrics", return_value={
            "cpu_percent": 5.0, "ram_total_gb": 16.0,
            "ram_used_gb": 4.0, "ram_percent": 25.0, "vram_used_mb": None,
        }):
            record = await collector.collect_once()

        inserted = mock_table.insert.call_args[0][0]
        assert inserted["ollama_ok"] is False
        assert inserted["active_models"] == []

    @pytest.mark.asyncio
    async def test_collect_once_swallows_supabase_error(self):
        """collect_once() geeft geen exception als Supabase write mislukt."""
        mock_supabase = MagicMock()
        mock_supabase.table.side_effect = Exception("Supabase error")

        mock_ollama = MagicMock()
        mock_ollama.health = AsyncMock(return_value={"status": "ok", "models": {"models": []}})

        collector = OllamaMetricsCollector(mock_supabase, mock_ollama)
        with patch("monitoring.ollama_metrics._collect_host_metrics", return_value={
            "cpu_percent": 0.0, "ram_total_gb": 8.0,
            "ram_used_gb": 2.0, "ram_percent": 25.0, "vram_used_mb": None,
        }):
            # Mag geen exception gooien
            record = await collector.collect_once()
        assert record is not None


# ═══════════════════════════════════════════════════════════════════════════════
# 1A.12.2 — RagMetricsTimer
# ═══════════════════════════════════════════════════════════════════════════════

class TestRagMetricsTimer:

    def test_records_latency(self):
        """RagMetricsTimer meet de latentie van de with-block."""
        mock_supabase = MagicMock()
        mock_table = MagicMock()
        mock_supabase.table.return_value = mock_table
        mock_table.insert.return_value = mock_table
        mock_table.execute.return_value = MagicMock(data=[])

        timer = RagMetricsTimer(mock_supabase, tenant_id="t-1", query_mode="documenten")
        with timer:
            time.sleep(0.05)  # 50ms

        inserted = mock_table.insert.call_args[0][0]
        assert inserted["latency_ms"] >= 40  # lichte marge
        assert inserted["tenant_id"] == "t-1"
        assert inserted["query_mode"] == "documenten"

    def test_records_chunks(self):
        """record_chunks() slaat chunk-tellingen en similarity scores op."""
        mock_supabase = MagicMock()
        mock_table = MagicMock()
        mock_supabase.table.return_value = mock_table
        mock_table.insert.return_value = mock_table
        mock_table.execute.return_value = MagicMock(data=[])

        # Namaak chunks met similarity attribuut
        chunk1 = MagicMock()
        chunk1.similarity = 0.85
        chunk1.bron_systeem = "kennisbank"
        chunk2 = MagicMock()
        chunk2.similarity = 0.72
        chunk2.bron_systeem = "exact_online"

        timer = RagMetricsTimer(mock_supabase, tenant_id="t-2", query_mode="beide")
        with timer:
            timer.record_chunks([chunk1, chunk2], used=2)
            timer.record_answer(found=True)

        inserted = mock_table.insert.call_args[0][0]
        assert inserted["chunks_retrieved"] == 2
        assert inserted["chunks_used"] == 2
        assert abs(inserted["top_similarity_score"] - 0.85) < 0.001
        assert inserted["answer_found"] is True
        assert set(inserted["bron_systemen"]) == {"kennisbank", "exact_online"}

    def test_log_rag_metrics_swallows_error(self):
        """log_rag_metrics() werpt geen exception als Supabase mislukt."""
        broken_supabase = MagicMock()
        broken_supabase.table.side_effect = Exception("DB error")

        metrics = RagQueryMetrics(tenant_id="t", query_mode="documenten")
        # Mag geen exception gooien
        log_rag_metrics(broken_supabase, metrics)


# ═══════════════════════════════════════════════════════════════════════════════
# 1A.12.3 — Admin API endpoints
# ═══════════════════════════════════════════════════════════════════════════════

class TestAdminMonitoringAPI:

    def _make_supabase_with_data(self, data: list):
        """Maakt een supabase-mock die `data` teruggeeft bij .execute()."""
        mock_sb = MagicMock()
        mock_table = MagicMock()
        mock_sb.table.return_value = mock_table
        mock_table.select.return_value = mock_table
        mock_table.order.return_value = mock_table
        mock_table.limit.return_value = mock_table
        mock_table.gte.return_value = mock_table
        mock_table.eq.return_value = mock_table
        mock_table.execute.return_value = MagicMock(data=data)
        return mock_sb

    def test_get_ollama_metrics_returns_200_for_admin(self):
        """Admin krijgt 200 + metrics lijst."""
        data = [{"collected_at": "2026-06-11T10:00:00Z", "cpu_percent": 15.0, "ollama_ok": True}]
        client = _admin_client(self._make_supabase_with_data(data))
        resp = client.get("/api/v1/admin/ollama/metrics")
        assert resp.status_code == 200
        body = resp.json()
        assert "metrics" in body
        assert body["count"] == 1

    def test_get_ollama_metrics_returns_403_for_non_admin(self):
        """Gewone gebruiker krijgt 403."""
        client = _user_client(self._make_supabase_with_data([]))
        resp = client.get("/api/v1/admin/ollama/metrics")
        assert resp.status_code == 403

    def test_get_rag_metrics_returns_200_for_admin(self):
        """Admin kan RAG-kwaliteitsmetrics ophalen."""
        data = [{"tenant_id": "t-1", "latency_ms": 1200, "answer_found": True}]
        client = _admin_client(self._make_supabase_with_data(data))
        resp = client.get("/api/v1/admin/rag/metrics")
        assert resp.status_code == 200
        assert resp.json()["count"] == 1

    def test_get_rag_summary_empty(self):
        """Leeg resultaat geeft total_queries=0 terug."""
        client = _admin_client(self._make_supabase_with_data([]))
        resp = client.get("/api/v1/admin/rag/summary")
        assert resp.status_code == 200
        assert resp.json()["total_queries"] == 0

    def test_get_rag_summary_with_data(self):
        """Samenvatting berekent antwoord-rate en gemiddelde latentie correct."""
        rows = [
            {"latency_ms": 1000, "answer_found": True,  "avg_similarity_score": 0.8, "provider_used": "ollama", "query_mode": "documenten"},
            {"latency_ms": 2000, "answer_found": False, "avg_similarity_score": 0.5, "provider_used": "openai",  "query_mode": "beide"},
            {"latency_ms": 3000, "answer_found": True,  "avg_similarity_score": 0.7, "provider_used": "ollama", "query_mode": "documenten"},
        ]
        client = _admin_client(self._make_supabase_with_data(rows))
        resp = client.get("/api/v1/admin/rag/summary")
        assert resp.status_code == 200
        body = resp.json()
        assert body["total_queries"] == 3
        assert body["answer_rate_pct"] == pytest.approx(66.7, abs=0.2)
        assert body["avg_latency_ms"] == 2000
        assert body["provider_distribution"]["ollama"] == 2
        assert body["provider_distribution"]["openai"] == 1

    def test_get_sync_status_returns_200_for_admin(self):
        """Admin kan sync-status ophalen."""
        data = [{"status": "voltooid", "source_system": "exact_online", "records_verwerkt": 42}]
        client = _admin_client(self._make_supabase_with_data(data))
        resp = client.get("/api/v1/admin/sync/status")
        assert resp.status_code == 200
        body = resp.json()
        assert body["total_runs"] == 1
        assert body["by_status"]["voltooid"] == 1

    def test_get_sync_status_returns_403_for_non_admin(self):
        """Gewone gebruiker mag sync-status niet zien."""
        client = _user_client(self._make_supabase_with_data([]))
        resp = client.get("/api/v1/admin/sync/status")
        assert resp.status_code == 403


# ═══════════════════════════════════════════════════════════════════════════════
# 1A.13.2 — Provider-switch: Ollama down → OpenAI fallback
# ═══════════════════════════════════════════════════════════════════════════════

class TestProviderSwitch:

    def test_select_provider_falls_back_to_openai_when_ollama_down(self):
        """Als Ollama niet beschikbaar is, valt select_provider() terug op OpenAI."""
        from llm.openai_provider import OpenAIProvider
        result = select_provider(
            openai_api_key="sk-test-key",
            ollama_available=False,
            data_sensitive=True,
            client_plan=ClientPlan.STARTER,
        )
        assert result.provider_name == "openai"

    def test_select_provider_uses_ollama_when_available(self):
        """Als Ollama beschikbaar is en data_sensitive=True, wordt Ollama gekozen."""
        mock_ollama = MagicMock()
        result = select_provider(
            openai_api_key="sk-test",
            ollama_client=mock_ollama,
            ollama_available=True,
            data_sensitive=True,
            client_plan=ClientPlan.STARTER,
        )
        assert result.provider_name == "ollama"

    def test_select_provider_raises_when_no_providers(self):
        """Als geen enkele provider beschikbaar is, gooit select_provider LLMProviderError."""
        with pytest.raises(LLMProviderError):
            select_provider(
                openai_api_key="",
                ollama_available=False,
                data_sensitive=False,
                client_plan=ClientPlan.STARTER,
            )

    @pytest.mark.asyncio
    async def test_get_llm_provider_returns_503_when_nothing_available(self):
        """chat.get_llm_provider() geeft HTTP 503 als geen provider beschikbaar is."""
        from fastapi import HTTPException
        from api.chat import get_llm_provider
        from core.config import Settings

        settings = Settings(
            openai_api_key="",
            supabase_url="https://x.supabase.co",
            supabase_service_role_key="placeholder",
            stripe_secret_key="sk_test",
        )

        with patch("api.chat.select_provider", side_effect=LLMProviderError("none", "geen providers")):
            with pytest.raises(HTTPException) as exc_info:
                await get_llm_provider(settings)

        assert exc_info.value.status_code == 503


# ═══════════════════════════════════════════════════════════════════════════════
# 1A.13.3 — RLS-isolatietest: tenant A ziet nooit chunks van tenant B
# ═══════════════════════════════════════════════════════════════════════════════

class TestRlsIsolation:
    """
    Hard vereiste: multi-tenant isolatie in de RAG pipeline.
    Elke query filtert altijd op tenant_id.
    Tenant A mag nooit chunks van Tenant B zien.
    """

    @pytest.mark.asyncio
    async def test_retrieve_kennisbank_filters_on_tenant_id(self):
        """retrieve_hybrid() filtert op tenant_id — ander tenant's data nooit teruggegeven."""
        from rag.retrieval import retrieve_hybrid

        tenant_a = "tenant-aaa"
        tenant_b = "tenant-bbb"

        call_args_log = []

        # Track wat er wordt doorgegeven aan RPC
        def rpc_side_effect(fn_name, params):
            call_args_log.append(params)
            # Simuleert correcte RLS: geef lege resultaten terug (tenant_a's eigen data)
            return MagicMock(execute=MagicMock(return_value=MagicMock(data=[])))

        mock_sb = MagicMock()
        mock_sb.rpc = rpc_side_effect

        mock_ollama = MagicMock()
        mock_ollama.embed = AsyncMock(return_value=[0.1] * 768)

        chunks = await retrieve_hybrid(
            query="geheime info",
            tenant_id=tenant_a,
            supabase=mock_sb,
            ollama=mock_ollama,
        )

        # Tenant A mag geen chunks van tenant B zien
        assert all(
            getattr(c, "tenant_id", tenant_a) != tenant_b
            for c in chunks
        ), "KRITIEK: Tenant A ontving chunks van Tenant B!"

        # Controleer dat de query altijd match_tenant_id doorgeeft
        assert len(call_args_log) > 0
        for call_params in call_args_log:
            assert call_params.get("match_tenant_id") == tenant_a, \
                f"RPC-aanroep zonder juist tenant_id filter: {call_params}"

    @pytest.mark.asyncio
    async def test_retrieve_multi_source_passes_tenant_id(self):
        """retrieve_multi_source() geeft altijd tenant_id door aan beide retrieval-stappen."""
        from rag.multi_source import retrieve_multi_source

        call_log = []
        mock_sb = MagicMock()
        mock_sb.rpc = MagicMock()

        def rpc_side_effect(fn_name, params):
            call_log.append({"fn": fn_name, "params": params})
            return MagicMock(execute=MagicMock(return_value=MagicMock(data=[])))

        mock_sb.rpc = rpc_side_effect

        mock_ollama = MagicMock()
        mock_ollama.embed = AsyncMock(return_value=[0.1] * 768)

        my_tenant_id = "tenant-xyz"
        await retrieve_multi_source(
            query="test vraag",
            tenant_id=my_tenant_id,
            supabase=mock_sb,
            ollama=mock_ollama,
            query_mode="beide",
        )

        # Elke RPC-aanroep moet het juiste tenant_id bevatten
        for call in call_log:
            params = call["params"]
            assert params.get("p_tenant_id") == my_tenant_id, \
                f"RPC '{call['fn']}' had geen tenant_id filter: {params}"
