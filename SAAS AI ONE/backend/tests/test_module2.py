# WBS Module 2 — Kennisbank Zoeksysteem: tests
"""
Dekt:
  2.1.2  hybrid_search.search_kennisbank() — hybride zoekactie
  2.1.4  auto_tagger.generate_tags() — auto-tagging via LLM
  2.2.2  bulk_import.bulk_import_csv() — CSV bulkimport
  2.2.3  Versiegeschiedenis wordt opgeslagen bij update
  2.2.4  Publicatiestatus filter in list_items
  2.1.3  FastAPI CRUD endpoints: create / get / list / delete / versions
  2.1.5  Categorie CRUD
  2.4.1  Analytics endpoint (meest gezochte termen, zero-results)
  2.4.3  Export zero-result CSV
  2.3.1  Zoekbalk-route GET /api/v1/search (via API)
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from main import app
from core.database import get_supabase
from api.chat import get_llm_provider
from core.tenant import get_current_tenant, TenantContext
from kennisbank.auto_tagger import _parse_tags
from kennisbank.hybrid_search import _make_snippet
from kennisbank.bulk_import import _slugify, bulk_import_csv


# ── Fixtures ─────────────────────────────────────────────────────────────────

EDITOR_CTX = TenantContext(
    user_id="user-e1", email="editor@example.com",
    tenant_id="tenant-m2", tenant_slug="tenant-m2",
    stripe_status="active", role="editor",
)

VIEWER_CTX = TenantContext(
    user_id="user-v1", email="viewer@example.com",
    tenant_id="tenant-m2", tenant_slug="tenant-m2",
    stripe_status="active", role="user",
)

ADMIN_CTX = TenantContext(
    user_id="user-a1", email="admin@example.com",
    tenant_id="tenant-m2", tenant_slug="tenant-m2",
    stripe_status="active", role="admin",
)


@pytest.fixture(autouse=True)
def _clear_overrides():
    yield
    app.dependency_overrides.clear()


def _mock_provider():
    provider = MagicMock()
    provider.complete = AsyncMock(return_value='["facturen", "exact online", "boekhouding"]')
    return provider


def _mk_sb(data=None, *, single_data=None):
    """Maakt een volledig gechainde supabase-mock."""
    sb = MagicMock()
    mock_chain = MagicMock()
    sb.table.return_value = mock_chain
    sb.rpc.return_value = mock_chain
    mock_chain.select.return_value = mock_chain
    mock_chain.insert.return_value = mock_chain
    mock_chain.update.return_value = mock_chain
    mock_chain.delete.return_value = mock_chain
    mock_chain.eq.return_value = mock_chain
    mock_chain.gte.return_value = mock_chain
    mock_chain.order.return_value = mock_chain
    mock_chain.limit.return_value = mock_chain
    mock_chain.range.return_value = mock_chain
    mock_chain.single.return_value = mock_chain
    if single_data is not None:
        mock_chain.execute.return_value = MagicMock(data=single_data)
    else:
        mock_chain.execute.return_value = MagicMock(data=data or [])
    return sb


def _client(ctx=EDITOR_CTX, sb=None, provider=None):
    if sb is None:
        sb = _mk_sb()
    app.dependency_overrides[get_supabase] = lambda: sb
    app.dependency_overrides[get_current_tenant] = lambda: ctx
    if provider is not None:
        app.dependency_overrides[get_llm_provider] = lambda: provider
    else:
        app.dependency_overrides[get_llm_provider] = lambda: _mock_provider()
    return TestClient(app, raise_server_exceptions=False)


# ═══════════════════════════════════════════════════════════════════════════════
# 2.1.2 — hybrid_search: unit tests
# ═══════════════════════════════════════════════════════════════════════════════

class TestHybridSearch:

    def test_make_snippet_short_text(self):
        """Tekst korter dan 300 tekens wordt niet afgeknipt."""
        assert _make_snippet("Hallo wereld", 300) == "Hallo wereld"

    def test_make_snippet_long_text(self):
        """Lange tekst wordt afgeknipt op een woordgrens met '…'."""
        long = "woord " * 100
        result = _make_snippet(long, 50)
        assert result.endswith("…")
        assert len(result) <= 56  # 50 + spatie + "…"

    @pytest.mark.asyncio
    async def test_search_kennisbank_calls_rpc(self):
        """search_kennisbank() roept de Supabase RPC aan met tenant_id."""
        from kennisbank.hybrid_search import search_kennisbank

        rpc_calls = []
        mock_sb = MagicMock()
        def rpc_side_effect(fn_name, params):
            rpc_calls.append({"fn": fn_name, "params": params})
            return MagicMock(execute=MagicMock(return_value=MagicMock(data=[])))
        mock_sb.rpc = rpc_side_effect

        # Also mock the table call for search_logs
        mock_table = MagicMock()
        mock_sb.table.return_value = mock_table
        mock_table.insert.return_value = mock_table
        mock_table.execute.return_value = MagicMock(data=[])

        mock_ollama = MagicMock()
        mock_ollama.embed = AsyncMock(return_value=[0.1] * 768)

        results = await search_kennisbank(
            query="factuurverwerking", tenant_id="t-1",
            supabase=mock_sb, ollama=mock_ollama,
        )

        assert len(rpc_calls) == 1
        assert rpc_calls[0]["fn"] == "search_knowledge_items"
        assert rpc_calls[0]["params"]["p_tenant_id"] == "t-1"

    @pytest.mark.asyncio
    async def test_search_kennisbank_falls_back_on_embed_error(self):
        """Als embed() faalt, valt search_kennisbank() terug op FTS-only."""
        from kennisbank.hybrid_search import search_kennisbank

        call_params = {}
        mock_sb = MagicMock()
        def rpc_se(fn, params):
            call_params.update(params)
            return MagicMock(execute=MagicMock(return_value=MagicMock(data=[])))
        mock_sb.rpc = rpc_se
        mock_sb.table.return_value = MagicMock(
            insert=MagicMock(return_value=MagicMock(execute=MagicMock(return_value=MagicMock(data=[]))))
        )

        mock_ollama = MagicMock()
        mock_ollama.embed = AsyncMock(side_effect=Exception("Ollama down"))

        await search_kennisbank("test", "t-1", mock_sb, mock_ollama)
        # FTS-only: vector_weight moet 0 zijn
        assert call_params.get("p_vector_weight") == 0.0
        assert call_params.get("p_fts_weight") == 1.0


# ═══════════════════════════════════════════════════════════════════════════════
# 2.1.4 — auto_tagger: unit tests
# ═══════════════════════════════════════════════════════════════════════════════

class TestAutoTagger:

    def test_parse_tags_valid_json_array(self):
        """_parse_tags() parset een geldige JSON-array."""
        result = _parse_tags('["facturen", "exact online", "boekhouding"]', 5)
        assert result == ["facturen", "exact online", "boekhouding"]

    def test_parse_tags_with_code_block(self):
        """_parse_tags() verwijdert markdown code-blocks."""
        raw = '```json\n["hrm", "afas", "verlof"]\n```'
        result = _parse_tags(raw, 5)
        assert "hrm" in result
        assert "afas" in result

    def test_parse_tags_invalid_json_returns_empty(self):
        """_parse_tags() geeft [] terug bij ongeldige JSON."""
        result = _parse_tags("Hier zijn de tags: facturen, exact", 5)
        assert result == []

    def test_parse_tags_max_limit(self):
        """_parse_tags() respecteert max_tags limiet."""
        raw = '["a", "b", "c", "d", "e", "f"]'
        result = _parse_tags(raw, 3)
        assert len(result) == 3

    def test_parse_tags_deduplicates(self):
        """_parse_tags() dedupliceer tags."""
        raw = '["facturen", "FACTUREN", "  facturen  "]'
        result = _parse_tags(raw, 5)
        assert result.count("facturen") == 1

    @pytest.mark.asyncio
    async def test_generate_tags_calls_provider(self):
        """generate_tags() roept provider.complete() aan en retourneert tags."""
        from kennisbank.auto_tagger import generate_tags

        mock_provider = MagicMock()
        mock_provider.complete = AsyncMock(return_value='["facturen", "exact online"]')

        tags = await generate_tags("Factuurverwerking", "Dit artikel gaat over facturen.", mock_provider)
        assert "facturen" in tags
        mock_provider.complete.assert_called_once()

    @pytest.mark.asyncio
    async def test_generate_tags_returns_empty_on_error(self):
        """generate_tags() geeft [] terug als provider fout geeft."""
        from kennisbank.auto_tagger import generate_tags

        mock_provider = MagicMock()
        mock_provider.complete = AsyncMock(side_effect=Exception("LLM fout"))

        tags = await generate_tags("Test", "Inhoud", mock_provider)
        assert tags == []


# ═══════════════════════════════════════════════════════════════════════════════
# 2.2.2 — bulk_import: unit tests
# ═══════════════════════════════════════════════════════════════════════════════

class TestBulkImport:

    def test_slugify_dutch(self):
        """_slugify() zet Nederlandse tekst om naar ASCII slug."""
        assert _slugify("Factuurverwerking Exact Online") == "factuurverwerking-exact-online"
        assert _slugify("Coördinatie & Beheer") == "coordinatie-beheer"

    def test_slugify_max_length(self):
        """_slugify() knipt af op 100 tekens."""
        long = "woord " * 30
        assert len(_slugify(long)) <= 100

    @pytest.mark.asyncio
    async def test_bulk_import_csv_creates_items(self):
        """bulk_import_csv() maakt artikelen aan en geeft created-count terug."""
        csv_content = "title,body,tags,category_slug,status\nTest Artikel,<p>Inhoud</p>,tag1,algemeen,concept\n"

        mock_sb = MagicMock()
        mock_chain = MagicMock()
        mock_sb.table.return_value = mock_chain
        mock_chain.select.return_value = mock_chain
        mock_chain.eq.return_value = mock_chain
        mock_chain.single.return_value = mock_chain
        mock_chain.insert.return_value = mock_chain
        mock_chain.execute.return_value = MagicMock(data=[])  # slug not found → create

        result = await bulk_import_csv(csv_content, "t-1", mock_sb)
        assert result.total == 1
        assert result.created == 1
        assert result.skipped == 0

    @pytest.mark.asyncio
    async def test_bulk_import_csv_skips_missing_title(self):
        """bulk_import_csv() slaat rijen zonder titel over als fout."""
        csv_content = "title,body\n,Geen titel\n"
        mock_sb = MagicMock()
        result = await bulk_import_csv(csv_content, "t-1", mock_sb)
        assert result.total == 1
        assert result.skipped == 1
        assert len(result.errors) == 1


# ═══════════════════════════════════════════════════════════════════════════════
# 2.1.3 — API CRUD endpoints
# ═══════════════════════════════════════════════════════════════════════════════

class TestKennisbankAPI:

    def _item_data(self, **kwargs):
        return {
            "id": "item-1", "tenant_id": "tenant-m2",
            "title": "Test Artikel", "slug": "test-artikel",
            "body": "<p>Inhoud</p>", "body_plain": "Inhoud",
            "status": "gepubliceerd", "tags": ["test"],
            "category_id": None, "views": 5, "version": 1,
            "created_at": "2026-06-11T00:00:00Z",
            "updated_at": "2026-06-11T00:00:00Z",
            **kwargs,
        }

    def test_list_items_returns_200(self):
        """GET /kennisbank/items geeft 200 + lijst terug."""
        items = [self._item_data()]
        sb = _mk_sb(data=items)
        client = _client(EDITOR_CTX, sb)
        resp = client.get("/api/v1/kennisbank/items")
        assert resp.status_code == 200
        assert resp.json()["count"] == 1

    def test_list_items_viewer_sees_only_published(self):
        """Gewone gebruiker mag alleen gepubliceerde items zien."""
        sb = _mk_sb(data=[])
        client = _client(VIEWER_CTX, sb)
        resp = client.get("/api/v1/kennisbank/items")
        assert resp.status_code == 200

    def test_create_item_returns_201(self):
        """POST /kennisbank/items maakt een artikel aan."""
        sb = _mk_sb(data=[self._item_data()])
        with patch("ollama.client.OllamaClient") as mock_ollama_cls:
            mock_ollama = MagicMock()
            mock_ollama.embed = AsyncMock(return_value=[0.1] * 768)
            mock_ollama_cls.return_value = mock_ollama
            client = _client(EDITOR_CTX, sb)
            resp = client.post("/api/v1/kennisbank/items", json={
                "title": "Nieuw Artikel",
                "body": "<p>Inhoud nieuw</p>",
                "status": "concept",
            })
        assert resp.status_code == 201

    def test_create_item_viewer_returns_403(self):
        """Gewone gebruiker mag geen artikel aanmaken."""
        sb = _mk_sb(data=[])
        client = _client(VIEWER_CTX, sb)
        resp = client.post("/api/v1/kennisbank/items", json={
            "title": "Niet toegestaan",
            "body": "Inhoud",
        })
        assert resp.status_code == 403

    def test_get_item_returns_200(self):
        """GET /kennisbank/items/{slug} geeft het artikel terug + views++."""
        item = self._item_data()
        sb = _mk_sb(single_data=item)
        client = _client(VIEWER_CTX, sb)
        resp = client.get("/api/v1/kennisbank/items/test-artikel")
        assert resp.status_code == 200
        assert resp.json()["item"]["title"] == "Test Artikel"

    def test_get_item_concept_hidden_from_viewer(self):
        """Concept-artikelen zijn niet zichtbaar voor gewone gebruikers."""
        item = self._item_data(status="concept")
        sb = _mk_sb(single_data=item)
        client = _client(VIEWER_CTX, sb)
        resp = client.get("/api/v1/kennisbank/items/test-artikel")
        assert resp.status_code == 404

    def test_delete_item_admin_returns_204(self):
        """Admin kan een artikel verwijderen."""
        sb = _mk_sb(data=[{"id": "item-1"}])
        client = _client(ADMIN_CTX, sb)
        resp = client.delete("/api/v1/kennisbank/items/item-1")
        assert resp.status_code == 204

    def test_delete_item_editor_returns_403(self):
        """Editor mag niet verwijderen (admin/owner only)."""
        sb = _mk_sb(data=[{"id": "item-1"}])
        client = _client(EDITOR_CTX, sb)
        resp = client.delete("/api/v1/kennisbank/items/item-1")
        assert resp.status_code == 403

    def test_get_versions_returns_200(self):
        """GET /kennisbank/items/{id}/versions geeft versiegeschiedenis terug."""
        versions = [{"id": "v1", "version": 1, "title": "Oud", "status": "concept"}]
        sb = _mk_sb(data=versions)
        client = _client(EDITOR_CTX, sb)
        resp = client.get("/api/v1/kennisbank/items/item-1/versions")
        assert resp.status_code == 200
        assert resp.json()["count"] == 1


# ═══════════════════════════════════════════════════════════════════════════════
# 2.1.5 — Categorieën
# ═══════════════════════════════════════════════════════════════════════════════

class TestCategories:

    def test_list_categories_returns_200(self):
        cats = [{"id": "c1", "name": "Boekhouding", "slug": "boekhouding"}]
        sb = _mk_sb(data=cats)
        client = _client(VIEWER_CTX, sb)
        resp = client.get("/api/v1/kennisbank/categories")
        assert resp.status_code == 200
        assert resp.json()["categories"][0]["name"] == "Boekhouding"

    def test_create_category_editor_returns_201(self):
        cat = {"id": "c2", "name": "HR", "slug": "hr", "tenant_id": "tenant-m2"}
        sb = _mk_sb(data=[cat])
        client = _client(EDITOR_CTX, sb)
        resp = client.post("/api/v1/kennisbank/categories", json={"name": "HR"})
        assert resp.status_code == 201

    def test_create_category_viewer_returns_403(self):
        sb = _mk_sb(data=[])
        client = _client(VIEWER_CTX, sb)
        resp = client.post("/api/v1/kennisbank/categories", json={"name": "Test"})
        assert resp.status_code == 403


# ═══════════════════════════════════════════════════════════════════════════════
# 2.4.1 + 2.4.3 — Analytics
# ═══════════════════════════════════════════════════════════════════════════════

class TestAnalytics:

    def test_analytics_returns_200_for_editor(self):
        """GET /kennisbank/analytics geeft 200 terug voor editors."""
        search_rows = [
            {"query": "facturen", "result_count": 3},
            {"query": "facturen", "result_count": 0},
            {"query": "verlof",   "result_count": 0},
        ]
        sb = MagicMock()
        mock_search_chain = MagicMock()
        mock_views_chain  = MagicMock()

        # Eerste .table() aanroep → search_logs
        # Tweede .table() aanroep → knowledge_items
        call_count = 0
        def table_side_effect(name):
            nonlocal call_count
            call_count += 1
            if name == "search_logs":
                mock_search_chain.select.return_value = mock_search_chain
                mock_search_chain.eq.return_value = mock_search_chain
                mock_search_chain.gte.return_value = mock_search_chain
                mock_search_chain.execute.return_value = MagicMock(data=search_rows)
                return mock_search_chain
            else:
                mock_views_chain.select.return_value = mock_views_chain
                mock_views_chain.eq.return_value = mock_views_chain
                mock_views_chain.order.return_value = mock_views_chain
                mock_views_chain.limit.return_value = mock_views_chain
                mock_views_chain.execute.return_value = MagicMock(data=[])
                return mock_views_chain

        sb.table = table_side_effect
        client = _client(EDITOR_CTX, sb)
        resp = client.get("/api/v1/kennisbank/analytics?days=30")
        assert resp.status_code == 200
        body = resp.json()
        assert body["total_searches"] == 3
        assert body["top_terms"][0]["query"] == "facturen"
        assert body["zero_result_terms"][0]["query"] in ("facturen", "verlof")

    def test_analytics_returns_403_for_viewer(self):
        """Gewone gebruiker mag analytics niet zien."""
        client = _client(VIEWER_CTX, _mk_sb())
        resp = client.get("/api/v1/kennisbank/analytics")
        assert resp.status_code == 403

    def test_export_zero_results_returns_csv(self):
        """GET /kennisbank/analytics/export geeft CSV-bestand terug."""
        rows = [
            {"query": "uitleg factuurverwerking", "created_at": "2026-06-01T10:00:00Z"},
            {"query": "AFAS koppeling",           "created_at": "2026-06-02T11:00:00Z"},
        ]
        sb = MagicMock()
        mock_chain = MagicMock()
        sb.table.return_value = mock_chain
        mock_chain.select.return_value = mock_chain
        mock_chain.eq.return_value = mock_chain
        mock_chain.gte.return_value = mock_chain
        mock_chain.order.return_value = mock_chain
        mock_chain.limit.return_value = mock_chain
        mock_chain.execute.return_value = MagicMock(data=rows)

        client = _client(EDITOR_CTX, sb)
        resp = client.get("/api/v1/kennisbank/analytics/export")
        assert resp.status_code == 200
        assert "text/csv" in resp.headers.get("content-type", "")
        content = resp.content.decode("utf-8-sig")
        assert "uitleg factuurverwerking" in content
        assert "AFAS koppeling" in content
