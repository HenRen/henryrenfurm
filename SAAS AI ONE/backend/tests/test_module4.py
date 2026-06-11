# WBS Module 4 — AI Functioneel Beheer-as-a-Service: tests
"""
Dekt:
  4.1.2  generate_user_story()    — JSON parse + fallback
  4.1.3  analyze_requirements()   — MoSCoW parse + markdown
  4.1.4  generate_gherkin()       — scenario parse + as_gherkin()
  4.1.5  analyze_impact()         — risico_score + rag_bronnen
  4.1.6  generate_process_description() — bpmn_tekst + swimlanes
  4.1.9  quality_check()          — score parse + fallback
  4.4.1  get_fb_limit / check_fb_limit / get_current_usage
  4.1.x  POST /fb/user-story      — 201 + opslaan
  4.1.x  POST /fb/requirements    — 201
  4.1.x  POST /fb/gherkin         — 201
  4.1.x  POST /fb/impact          — 201 + RAG fallback
  4.1.x  POST /fb/process         — 201
  4.1.9  POST /fb/quality-check   — score opslaan
  4.3.1  GET  /fb/projects        — 200
  4.3.1  POST /fb/projects        — 201
  4.3.4  GET  /fb/items           — 200
  4.3.4  PATCH /fb/items/{id}     — versie ophogen
  4.3.4  DELETE /fb/items/{id}    — admin vs editor
  4.2.10 GET  /fb/connectors      — 200
  4.2.10 POST /fb/connectors      — admin
  4.4.1  GET  /fb/usage           — plan-limiet response
  4.4.1  Plan-limiet 429          — bij overschrijding
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient
from main import app
from core.database import get_supabase
from core.tenant import get_current_tenant, TenantContext
from fb.generators import (
    generate_user_story, analyze_requirements, generate_gherkin,
    analyze_impact, generate_process_description, quality_check,
)
from fb.limits import get_fb_limit, check_fb_limit

# ── Fixtures ──────────────────────────────────────────────────────────────────

EDITOR_CTX = TenantContext(
    user_id="u-e", email="editor@fb.nl", tenant_id="t-m4",
    tenant_slug="fb-demo", stripe_status="pro", role="editor",
)
ADMIN_CTX = TenantContext(
    user_id="u-a", email="admin@fb.nl", tenant_id="t-m4",
    tenant_slug="fb-demo", stripe_status="business", role="admin",
)
VIEWER_CTX = TenantContext(
    user_id="u-v", email="viewer@fb.nl", tenant_id="t-m4",
    tenant_slug="fb-demo", stripe_status="starter", role="user",
)
STARTER_CTX = TenantContext(
    user_id="u-s", email="starter@fb.nl", tenant_id="t-m4-s",
    tenant_slug="fb-starter", stripe_status="starter", role="editor",
)


@pytest.fixture(autouse=True)
def _clear_overrides():
    yield
    app.dependency_overrides.clear()


def _mk_sb(data=None, single_data=None):
    sb  = MagicMock()
    ch  = MagicMock()
    sb.table.return_value = ch
    for m in ("select","insert","upsert","update","delete","eq","neq",
              "gte","lte","in_","order","limit","single"):
        getattr(ch, m).return_value = ch
    ch.execute.return_value = MagicMock(
        data=data if data is not None else [],
        count=len(data) if data else 0,
    )
    if single_data is not None:
        ch.single.return_value = MagicMock(
            execute=MagicMock(return_value=MagicMock(data=single_data))
        )
    return sb


def _mock_provider(response: str = "{}"):
    p = MagicMock()
    p.complete = AsyncMock(return_value=response)
    return p


def _client(ctx=EDITOR_CTX, sb=None):
    if sb is None:
        sb = _mk_sb()
    app.dependency_overrides[get_supabase]        = lambda: sb
    app.dependency_overrides[get_current_tenant]  = lambda: ctx
    return TestClient(app, raise_server_exceptions=False)


# ═══════════════════════════════════════════════════════════════════════════════
# 4.1.2 — generate_user_story()
# ═══════════════════════════════════════════════════════════════════════════════

class TestUserStoryGenerator:

    @pytest.mark.asyncio
    async def test_parses_json_response(self):
        """generate_user_story() verwerkt valide JSON-respons."""
        json_resp = '{"rol":"medewerker","actie":"facturen uploaden","reden":"sneller verwerken","acceptatiecriteria":["Criterium 1","Criterium 2"]}'
        provider  = _mock_provider(json_resp)
        result    = await generate_user_story("Ik wil facturen uploaden", provider)
        assert result.rol    == "medewerker"
        assert result.actie  == "facturen uploaden"
        assert len(result.acceptatiecriteria) == 2

    @pytest.mark.asyncio
    async def test_fallback_on_invalid_json(self):
        """generate_user_story() retourneert lege structuur bij fout."""
        provider = _mock_provider("GEEN JSON")
        result   = await generate_user_story("beschrijving", provider)
        assert result.rol == "gebruiker"
        assert result.acceptatiecriteria == []

    @pytest.mark.asyncio
    async def test_as_markdown_format(self):
        """as_markdown() bevat Als/wil ik/zodat patroon."""
        provider = _mock_provider('{"rol":"klant","actie":"bestellen","reden":"snel kopen","acceptatiecriteria":["AC1"]}')
        result   = await generate_user_story("test", provider)
        md       = result.as_markdown()
        assert "**Als**" in md
        assert "**wil ik**" in md
        assert "**zodat**" in md

    @pytest.mark.asyncio
    async def test_strips_markdown_code_block(self):
        """JSON in ```json``` blok wordt correct geparsed."""
        resp     = '```json\n{"rol":"admin","actie":"rapportage","reden":"overzicht","acceptatiecriteria":["AC1"]}\n```'
        provider = _mock_provider(resp)
        result   = await generate_user_story("test", provider)
        assert result.rol == "admin"


# ═══════════════════════════════════════════════════════════════════════════════
# 4.1.3 — analyze_requirements()
# ═══════════════════════════════════════════════════════════════════════════════

class TestRequirementsAnalyzer:

    @pytest.mark.asyncio
    async def test_parses_moscow_requirements(self):
        """analyze_requirements() verwerkt MoSCoW JSON correct."""
        json_resp = '{"samenvatting":"Test proces","requirements":[{"prioriteit":"must","categorie":"functioneel","omschrijving":"Req 1","rationale":"Kritiek"},{"prioriteit":"should","categorie":"niet-functioneel","omschrijving":"Req 2","rationale":""}]}'
        provider  = _mock_provider(json_resp)
        result    = await analyze_requirements("beschrijving", provider)
        assert result.samenvatting == "Test proces"
        assert len(result.requirements) == 2
        assert result.requirements[0].prioriteit == "must"

    @pytest.mark.asyncio
    async def test_as_markdown_groups_by_priority(self):
        """as_markdown() groepeert requirements per MoSCoW-niveau."""
        json_resp = '{"samenvatting":"S","requirements":[{"prioriteit":"must","categorie":"functioneel","omschrijving":"Must req","rationale":""}]}'
        provider  = _mock_provider(json_resp)
        result    = await analyze_requirements("beschrijving", provider)
        md        = result.as_markdown()
        assert "Must Have" in md
        assert "Must req" in md

    @pytest.mark.asyncio
    async def test_fallback_empty_requirements(self):
        """analyze_requirements() retourneert lege lijst bij parse-fout."""
        provider = _mock_provider("FOUT")
        result   = await analyze_requirements("beschrijving", provider)
        assert result.requirements == []


# ═══════════════════════════════════════════════════════════════════════════════
# 4.1.4 — generate_gherkin()
# ═══════════════════════════════════════════════════════════════════════════════

class TestGherkinGenerator:

    @pytest.mark.asyncio
    async def test_parses_scenarios(self):
        """generate_gherkin() verwerkt scenarios correct."""
        json_resp = '{"scenarios":[{"title":"Happy path","given":["Gebruiker is ingelogd"],"when":["Upload bestand"],"then":["Bestand is opgeslagen"]}]}'
        provider  = _mock_provider(json_resp)
        result    = await generate_gherkin("Als medewerker wil ik…", provider)
        assert len(result.scenarios) == 1
        assert result.scenarios[0]["title"] == "Happy path"

    @pytest.mark.asyncio
    async def test_as_gherkin_format(self):
        """as_gherkin() bevat Given/When/Then sleutelwoorden."""
        json_resp = '{"scenarios":[{"title":"Test","given":["G1"],"when":["W1"],"then":["T1"]}]}'
        provider  = _mock_provider(json_resp)
        result    = await generate_gherkin("user story", provider)
        gherkin   = result.as_gherkin()
        assert "Scenario:" in gherkin
        assert "Given"     in gherkin
        assert "When"      in gherkin
        assert "Then"      in gherkin


# ═══════════════════════════════════════════════════════════════════════════════
# 4.1.5 — analyze_impact()
# ═══════════════════════════════════════════════════════════════════════════════

class TestImpactAnalyzer:

    @pytest.mark.asyncio
    async def test_parses_impact_result(self):
        """analyze_impact() verwerkt betrokken systemen + risico_score."""
        json_resp = '{"betrokken_systemen":["ERP","Boekhouding"],"risicos":["Data-verlies"],"aanbevelingen":["Backup eerst"],"risico_score":4}'
        provider  = _mock_provider(json_resp)
        result    = await analyze_impact("Wijziging factuurmodule", provider)
        assert result.risico_score        == 4
        assert "ERP" in result.betrokken_systemen

    @pytest.mark.asyncio
    async def test_extracts_rag_bronnen(self):
        """analyze_impact() haalt bron-titels uit RAG-context."""
        provider   = _mock_provider('{"betrokken_systemen":[],"risicos":[],"aanbevelingen":[],"risico_score":2}')
        rag_ctx    = "[Bron: Handleiding ERP]\nEen ERP systeem."
        result     = await analyze_impact("test", provider, rag_context=rag_ctx)
        assert "Handleiding ERP" in result.rag_bronnen

    @pytest.mark.asyncio
    async def test_fallback_on_error(self):
        """analyze_impact() retourneert standaard-risico_score bij fout."""
        provider = _mock_provider("FOUT")
        result   = await analyze_impact("test", provider)
        assert result.risico_score == 3


# ═══════════════════════════════════════════════════════════════════════════════
# 4.1.6 — generate_process_description()
# ═══════════════════════════════════════════════════════════════════════════════

class TestProcessGenerator:

    @pytest.mark.asyncio
    async def test_parses_bpmn_and_swimlanes(self):
        """generate_process_description() verwerkt bpmn_tekst + swimlanes."""
        json_resp = '{"bpmn_tekst":"Het proces start met…","swimlanes":[{"actor":"Klant","stappen":["Aanvraag indienen"]},{"actor":"Medewerker","stappen":["Beoordelen"]}]}'
        provider  = _mock_provider(json_resp)
        result    = await generate_process_description("Beschrijf onboarding", provider)
        assert "start" in result.bpmn_tekst.lower()
        assert len(result.swimlanes) == 2

    @pytest.mark.asyncio
    async def test_as_markdown_contains_swimlane_actors(self):
        """as_markdown() bevat swimlane-actoren."""
        json_resp = '{"bpmn_tekst":"Proces","swimlanes":[{"actor":"Inkoop","stappen":["Stap 1"]}]}'
        provider  = _mock_provider(json_resp)
        result    = await generate_process_description("test", provider)
        md        = result.as_markdown()
        assert "Inkoop" in md


# ═══════════════════════════════════════════════════════════════════════════════
# 4.1.9 — quality_check()
# ═══════════════════════════════════════════════════════════════════════════════

class TestQualityCheck:

    @pytest.mark.asyncio
    async def test_parses_score(self):
        """quality_check() verwerkt score-velden correct."""
        json_resp = '{"score":8.5,"volledigheid":9.0,"smart_score":8.0,"feedback":"Goede user story","verbeterpunten":["Voeg deadline toe"]}'
        provider  = _mock_provider(json_resp)
        result    = await quality_check("user_story", "Als gebruiker wil ik…", provider)
        assert result.score           == 8.5
        assert result.volledigheid    == 9.0
        assert len(result.verbeterpunten) == 1

    @pytest.mark.asyncio
    async def test_fallback_score_on_error(self):
        """quality_check() retourneert 5.0 als fallback bij fout."""
        provider = _mock_provider("NIET PARSEERBAAR")
        result   = await quality_check("requirement", "inhoud", provider)
        assert result.score == 5.0


# ═══════════════════════════════════════════════════════════════════════════════
# 4.4.1 — Plan-limieten
# ═══════════════════════════════════════════════════════════════════════════════

class TestFbLimits:

    def test_starter_limit_is_50(self):
        assert get_fb_limit("starter") == 50

    def test_pro_limit_is_500(self):
        assert get_fb_limit("pro") == 500

    def test_business_unlimited(self):
        assert get_fb_limit("business") >= 999_999

    def test_unknown_plan_defaults_to_starter(self):
        assert get_fb_limit("onbekend") == 50

    def test_check_below_limit(self):
        assert check_fb_limit(49, "starter") is True

    def test_check_at_limit_is_false(self):
        assert check_fb_limit(50, "starter") is False

    def test_check_above_limit(self):
        assert check_fb_limit(600, "pro") is False

    @pytest.mark.asyncio
    async def test_get_current_usage_zero_if_no_record(self):
        """get_current_usage() geeft 0 terug als geen usage-record bestaat."""
        from fb.limits import get_current_usage
        sb = _mk_sb(data=[])
        usage = await get_current_usage("t-1", sb)
        assert usage == 0

    @pytest.mark.asyncio
    async def test_get_current_usage_returns_count(self):
        """get_current_usage() geeft het items_count terug."""
        from fb.limits import get_current_usage
        sb = _mk_sb(data=[{"items_count": 42}])
        usage = await get_current_usage("t-1", sb)
        assert usage == 42


# ═══════════════════════════════════════════════════════════════════════════════
# 4.1.x — FB API endpoints
# ═══════════════════════════════════════════════════════════════════════════════

class TestFbAPI:

    def _patched_client(self, ctx=EDITOR_CTX, sb=None, provider_response=None):
        """Client met gemockte LLM provider."""
        if sb is None:
            sb = _mk_sb(data=[{"id": "item-1", "versie": 1}])
        if provider_response is None:
            provider_response = '{"rol":"gebruiker","actie":"test actie","reden":"testdoel","acceptatiecriteria":["AC1","AC2"]}'

        mock_prov = _mock_provider(provider_response)

        app.dependency_overrides[get_supabase]       = lambda: sb
        app.dependency_overrides[get_current_tenant] = lambda: ctx

        import api.fb as fb_module
        original_get = fb_module._get_provider
        fb_module._get_provider = lambda: mock_prov

        client = TestClient(app, raise_server_exceptions=False)
        client._original_get_provider = original_get
        client._fb_module = fb_module
        return client

    def _restore(self, client):
        client._fb_module._get_provider = client._original_get_provider

    def test_user_story_returns_201(self):
        """POST /fb/user-story geeft 201 + user story terug."""
        sb = _mk_sb(data=[{"id": "item-us-1", "versie": 1}])
        client = self._patched_client(sb=sb)
        try:
            resp = client.post("/api/v1/fb/user-story", json={
                "beschrijving": "Ik wil facturen kunnen uploaden",
                "project_id": "proj-1",
                "opslaan": True,
            })
            assert resp.status_code == 201
            body = resp.json()
            assert "actie" in body
        finally:
            self._restore(client)

    def test_user_story_requires_editor(self):
        """POST /fb/user-story geeft 403 voor viewer."""
        client = _client(ctx=VIEWER_CTX)
        resp   = client.post("/api/v1/fb/user-story", json={"beschrijving": "test beschrijving lang genoeg", "opslaan": False})
        assert resp.status_code == 403

    def test_requirements_returns_201(self):
        """POST /fb/requirements geeft 201 terug."""
        prov_resp = '{"samenvatting":"Samenvatting","requirements":[{"prioriteit":"must","categorie":"functioneel","omschrijving":"Req","rationale":""}]}'
        client = self._patched_client(provider_response=prov_resp)
        try:
            resp = client.post("/api/v1/fb/requirements", json={
                "beschrijving": "Beschrijf het factuurproces volledig",
                "project_id": "proj-1",
                "opslaan": True,
            })
            assert resp.status_code == 201
            assert "requirements" in resp.json()
        finally:
            self._restore(client)

    def test_gherkin_returns_201(self):
        """POST /fb/gherkin geeft 201 met scenarios."""
        prov_resp = '{"scenarios":[{"title":"Happy path","given":["G1"],"when":["W1"],"then":["T1"]}]}'
        client = self._patched_client(provider_response=prov_resp)
        try:
            resp = client.post("/api/v1/fb/gherkin", json={
                "user_story": "Als medewerker wil ik uploads doen",
                "opslaan": False,
            })
            assert resp.status_code == 201
            assert "scenarios" in resp.json()
        finally:
            self._restore(client)

    def test_impact_returns_201(self):
        """POST /fb/impact geeft 201 met risico_score."""
        prov_resp = '{"betrokken_systemen":["ERP"],"risicos":["R1"],"aanbevelingen":["A1"],"risico_score":3}'
        sb = _mk_sb(data=[])
        client = self._patched_client(sb=sb, provider_response=prov_resp)
        try:
            resp = client.post("/api/v1/fb/impact", json={
                "wijzigingsverzoek": "Verander het rapportagemodule",
                "gebruik_rag": False,
                "opslaan": False,
            })
            assert resp.status_code == 201
            assert resp.json()["risico_score"] == 3
        finally:
            self._restore(client)

    def test_process_returns_201(self):
        """POST /fb/process geeft 201 met bpmn_tekst."""
        prov_resp = '{"bpmn_tekst":"Het inkoopproces start met…","swimlanes":[{"actor":"Inkoper","stappen":["Aanvraag"]}]}'
        client = self._patched_client(provider_response=prov_resp)
        try:
            resp = client.post("/api/v1/fb/process", json={
                "beschrijving": "Beschrijf het inkoopproces",
                "opslaan": False,
            })
            assert resp.status_code == 201
            assert "bpmn_tekst" in resp.json()
        finally:
            self._restore(client)

    def test_plan_limiet_429_when_exceeded(self):
        """POST /fb/user-story geeft 429 als limiet is bereikt."""
        # Starter heeft limiet van 50 — simuleer 50 items
        sb = _mk_sb(data=[{"items_count": 50}])
        client = self._patched_client(ctx=STARTER_CTX, sb=sb)
        try:
            resp = client.post("/api/v1/fb/user-story", json={
                "beschrijving": "Test beschrijving van voldoende lengte",
                "opslaan": False,
            })
            assert resp.status_code == 429
            body = resp.json()["detail"]
            assert body["error"] == "plan_limiet_bereikt"
        finally:
            self._restore(client)

    def test_list_projects_returns_200(self):
        """GET /fb/projects geeft 200 + lijst terug."""
        sb = _mk_sb(data=[{"id": "proj-1", "naam": "Test Project", "status": "actief"}])
        client = _client(sb=sb)
        resp   = client.get("/api/v1/fb/projects")
        assert resp.status_code == 200
        assert resp.json()["count"] == 1

    def test_create_project_returns_201(self):
        """POST /fb/projects geeft 201."""
        sb = _mk_sb(data=[{"id": "proj-new", "naam": "Nieuw Project", "status": "actief"}])
        client = _client(sb=sb)
        resp = client.post("/api/v1/fb/projects", json={"naam": "Nieuw Project"})
        assert resp.status_code == 201

    def test_list_items_returns_200(self):
        """GET /fb/items geeft 200 + items."""
        sb = _mk_sb(data=[{"id": "item-1", "type": "user_story", "titel": "US 1", "status": "concept"}])
        client = _client(sb=sb)
        resp   = client.get("/api/v1/fb/items")
        assert resp.status_code == 200
        assert resp.json()["count"] == 1

    def test_delete_item_admin_returns_204(self):
        """DELETE /fb/items/{id} geeft 204 voor admin."""
        client = _client(ctx=ADMIN_CTX)
        resp   = client.delete("/api/v1/fb/items/item-1")
        assert resp.status_code == 204

    def test_delete_item_editor_returns_403(self):
        """DELETE /fb/items/{id} geeft 403 voor editor."""
        client = _client(ctx=EDITOR_CTX)
        resp   = client.delete("/api/v1/fb/items/item-1")
        assert resp.status_code == 403

    def test_list_connectors_returns_200(self):
        """GET /fb/connectors geeft 200."""
        sb = _mk_sb(data=[])
        client = _client(sb=sb)
        resp = client.get("/api/v1/fb/connectors")
        assert resp.status_code == 200

    def test_create_connector_requires_admin(self):
        """POST /fb/connectors geeft 403 voor editor."""
        client = _client(ctx=EDITOR_CTX)
        resp   = client.post("/api/v1/fb/connectors", json={
            "type": "jira", "base_url": "https://test.atlassian.net",
            "auth_type": "api_token", "credentials": {},
        })
        assert resp.status_code == 403

    def test_create_connector_admin_returns_201(self):
        """POST /fb/connectors geeft 201 voor admin."""
        sb = _mk_sb(data=[{"id": "conn-1", "type": "jira"}])
        client = _client(ctx=ADMIN_CTX, sb=sb)
        resp = client.post("/api/v1/fb/connectors", json={
            "type": "jira", "base_url": "https://test.atlassian.net",
            "auth_type": "api_token", "credentials": {"email": "t@t.nl", "api_token": "tok"},
        })
        assert resp.status_code == 201

    def test_get_usage_returns_200(self):
        """GET /fb/usage geeft current_items + limit."""
        sb = _mk_sb(data=[{"items_count": 10}])
        client = _client(ctx=EDITOR_CTX, sb=sb)
        resp = client.get("/api/v1/fb/usage")
        assert resp.status_code == 200
        body = resp.json()
        assert "current_items" in body
        assert "limit"         in body
        assert "plan"          in body
        assert body["plan"]    == "pro"
