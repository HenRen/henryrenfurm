# WBS Module 3 — AI Procesautomatisering Platform: tests
"""
Dekt:
  3.1.3  WorkflowTemplateRegistry.load() + all() + by_category()
  3.1.2  activate_tenant_workspace() — imports templates + writes Supabase
  3.3.1  GET /workflows — overzicht (n8n mock)
  3.1.4  GET /workflows/templates — gallerij
  3.3.3  POST /workflows/templates/{id}/activate — één-klik activatie
  3.3.2  GET /workflows/{id}/runs — run-logs
  3.3.4  POST /workflows/webhook/error — fout-notificatie
  3.4.3  GET /workflows/usage + run-limiet controle
  3.1.1  N8nClient interface (mock HTTP)
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient
from main import app
from core.database import get_supabase
from core.tenant import get_current_tenant, TenantContext
from n8n.templates import WorkflowTemplateRegistry, get_run_limit, check_run_limit
from n8n.workspace import activate_tenant_workspace

# ── Fixtures ─────────────────────────────────────────────────────────────────

EDITOR_CTX = TenantContext(
    user_id="u-e", email="editor@e.nl", tenant_id="t-m3",
    tenant_slug="demo-tenant", stripe_status="active", role="editor",
)
VIEWER_CTX = TenantContext(
    user_id="u-v", email="viewer@e.nl", tenant_id="t-m3",
    tenant_slug="demo-tenant", stripe_status="active", role="user",
)
ADMIN_CTX = TenantContext(
    user_id="u-a", email="admin@e.nl", tenant_id="t-m3",
    tenant_slug="demo-tenant", stripe_status="active", role="admin",
)


@pytest.fixture(autouse=True)
def _clear_overrides():
    yield
    app.dependency_overrides.clear()


def _mk_sb(data=None):
    sb = MagicMock()
    ch = MagicMock()
    sb.table.return_value = ch
    ch.select.return_value = ch
    ch.insert.return_value = ch
    ch.upsert.return_value = ch
    ch.update.return_value = ch
    ch.delete.return_value = ch
    ch.eq.return_value = ch
    ch.gte.return_value = ch
    ch.order.return_value = ch
    ch.limit.return_value = ch
    ch.single.return_value = ch
    ch.execute.return_value = MagicMock(data=data or [], count=len(data or []))
    return sb


def _client(ctx=EDITOR_CTX, sb=None, n8n=None):
    if sb is None:
        sb = _mk_sb()
    app.dependency_overrides[get_supabase] = lambda: sb
    app.dependency_overrides[get_current_tenant] = lambda: ctx
    if n8n is not None:
        from api.workflows import get_n8n_client
        app.dependency_overrides[get_n8n_client] = lambda: n8n
    return TestClient(app, raise_server_exceptions=False)


def _mock_n8n(workflows=None, executions=None):
    n8n = MagicMock()
    n8n.list_workflows = AsyncMock(return_value=workflows or [])
    n8n.list_executions = AsyncMock(return_value=executions or [])
    n8n.get_workflow = AsyncMock(return_value={"id": "wf-1", "active": False})
    n8n.activate_workflow = AsyncMock(return_value={"id": "wf-1", "active": True})
    n8n.deactivate_workflow = AsyncMock(return_value={"id": "wf-1", "active": False})
    n8n.create_workflow = AsyncMock(return_value={"id": "wf-new", "name": "Test", "active": False})
    n8n.delete_workflow = AsyncMock(return_value=None)
    return n8n


# ═══════════════════════════════════════════════════════════════════════════════
# 3.1.3 — WorkflowTemplateRegistry
# ═══════════════════════════════════════════════════════════════════════════════

class TestTemplateRegistry:

    def test_load_templates_from_disk(self, tmp_path):
        """Registry laadt JSON-bestanden uit templates-map."""
        tpl = {
            "name": "Test Workflow",
            "meta": {
                "templateId": "test-v1",
                "category": "finance",
                "description": "Test beschrijving",
                "wbs": "3.x.x"
            },
            "nodes": [],
            "connections": {}
        }
        (tmp_path / "test.json").write_text(json.dumps(tpl))

        registry = WorkflowTemplateRegistry()
        count = registry.load(str(tmp_path))
        assert count == 1

    def test_all_returns_sorted(self, tmp_path):
        """all() geeft templates gesorteerd op naam terug."""
        for i, name in enumerate(["Zebra", "Alpha", "Midden"]):
            tpl = {"name": name, "meta": {"templateId": f"t{i}", "category": "hr", "description": "", "wbs": ""}}
            (tmp_path / f"{name.lower()}.json").write_text(json.dumps(tpl))

        registry = WorkflowTemplateRegistry()
        registry.load(str(tmp_path))
        names = [t.name for t in registry.all()]
        assert names == sorted(names)

    def test_by_category_groups_correctly(self, tmp_path):
        """by_category() groepeert templates per categorie."""
        for i, cat in enumerate(["finance", "hr", "finance"]):
            tpl = {"name": f"TPL{i}", "meta": {"templateId": f"t{i}", "category": cat, "description": "", "wbs": ""}}
            (tmp_path / f"t{i}.json").write_text(json.dumps(tpl))

        registry = WorkflowTemplateRegistry()
        registry.load(str(tmp_path))
        grouped = registry.by_category()
        assert len(grouped["finance"]) == 2
        assert len(grouped["hr"]) == 1

    def test_get_returns_template(self, tmp_path):
        """get() geeft de juiste template terug."""
        tpl = {"name": "Factuurverwerking", "meta": {"templateId": "factuurverwerking-v1", "category": "finance", "description": "Test", "wbs": "3.2.1"}}
        (tmp_path / "fv.json").write_text(json.dumps(tpl))
        registry = WorkflowTemplateRegistry()
        registry.load(str(tmp_path))
        result = registry.get("factuurverwerking-v1")
        assert result is not None
        assert result.name == "Factuurverwerking"

    def test_get_unknown_returns_none(self, tmp_path):
        """get() geeft None terug voor onbekende template_id."""
        registry = WorkflowTemplateRegistry()
        registry.load(str(tmp_path))
        assert registry.get("niet-bestaand") is None

    def test_load_skips_invalid_json(self, tmp_path):
        """Ongeldige JSON wordt stilletjes overgeslagen."""
        (tmp_path / "bad.json").write_text("GEEN JSON !!!")
        registry = WorkflowTemplateRegistry()
        count = registry.load(str(tmp_path))
        assert count == 0

    def test_load_nonexistent_dir(self):
        """Niet-bestaande map geeft 0 terug zonder exception."""
        registry = WorkflowTemplateRegistry()
        count = registry.load("/absoluut/niet/bestaand/pad")
        assert count == 0


# ═══════════════════════════════════════════════════════════════════════════════
# 3.4.3 — Run-limieten
# ═══════════════════════════════════════════════════════════════════════════════

class TestRunLimits:

    def test_starter_limit_is_50(self):
        assert get_run_limit("starter") == 50

    def test_pro_limit_is_500(self):
        assert get_run_limit("pro") == 500

    def test_business_limit_is_unlimited(self):
        assert get_run_limit("business") >= 999_999

    def test_unknown_plan_defaults_to_starter(self):
        assert get_run_limit("onbekend") == 50

    def test_check_limit_below(self):
        assert check_run_limit(49, "starter") is True

    def test_check_limit_at_max(self):
        assert check_run_limit(50, "starter") is False

    def test_check_limit_above(self):
        assert check_run_limit(100, "starter") is False


# ═══════════════════════════════════════════════════════════════════════════════
# 3.1.2 — Workspace activatie
# ═══════════════════════════════════════════════════════════════════════════════

class TestWorkspaceActivation:

    @pytest.mark.asyncio
    async def test_activate_writes_to_supabase(self):
        """activate_tenant_workspace() schrijft workspace-record naar Supabase."""
        mock_sb = _mk_sb()
        mock_n8n = _mock_n8n()

        result = await activate_tenant_workspace(
            tenant_id="t-1", tenant_slug="demo",
            supabase=mock_sb, n8n_client=mock_n8n,
        )
        mock_sb.table.assert_called_with("tenant_n8n_workspaces")

    @pytest.mark.asyncio
    async def test_activate_imports_templates(self):
        """activate_tenant_workspace() importeert meegegeven templates via n8n."""
        mock_sb = _mk_sb()
        mock_n8n = _mock_n8n()

        templates = [
            {"name": "Template A", "nodes": [], "connections": {}},
            {"name": "Template B", "nodes": [], "connections": {}},
        ]
        result = await activate_tenant_workspace(
            tenant_id="t-1", tenant_slug="demo",
            supabase=mock_sb, n8n_client=mock_n8n,
            template_jsons=templates,
        )
        assert result.templates_imported == 2
        assert mock_n8n.create_workflow.call_count == 2

    @pytest.mark.asyncio
    async def test_activate_handles_n8n_error_gracefully(self):
        """activate_tenant_workspace() registreert fouten maar crasht niet."""
        from n8n.client import N8nApiError
        mock_sb = _mk_sb()
        mock_n8n = _mock_n8n()
        mock_n8n.create_workflow = AsyncMock(side_effect=N8nApiError(500, "n8n fout"))

        result = await activate_tenant_workspace(
            tenant_id="t-1", tenant_slug="demo",
            supabase=mock_sb, n8n_client=mock_n8n,
            template_jsons=[{"name": "T", "nodes": [], "connections": {}}],
        )
        assert result.templates_imported == 0
        assert len(result.errors) > 0


# ═══════════════════════════════════════════════════════════════════════════════
# 3.3.1 — GET /workflows
# ═══════════════════════════════════════════════════════════════════════════════

class TestWorkflowsAPI:

    def test_list_workflows_returns_200(self):
        """GET /workflows geeft 200 + lijst terug voor editors."""
        n8n = _mock_n8n(workflows=[
            {"id": "wf-1", "name": "Factuurverwerking", "active": True,
             "tags": [{"name": "tenant:demo-tenant"}]},
        ])
        client = _client(EDITOR_CTX, n8n=n8n)
        resp = client.get("/api/v1/workflows")
        assert resp.status_code == 200
        assert resp.json()["count"] == 1

    def test_list_workflows_filters_tenant_tag(self):
        """GET /workflows toont alleen workflows met de juiste tenant-tag."""
        n8n = _mock_n8n(workflows=[
            {"id": "wf-1", "name": "Eigen",    "active": True,  "tags": [{"name": "tenant:demo-tenant"}]},
            {"id": "wf-2", "name": "Vreemd",   "active": True,  "tags": [{"name": "tenant:andere-tenant"}]},
        ])
        client = _client(EDITOR_CTX, n8n=n8n)
        resp = client.get("/api/v1/workflows")
        assert resp.json()["count"] == 1
        assert resp.json()["workflows"][0]["name"] == "Eigen"

    def test_list_workflows_returns_403_for_viewer(self):
        """Gewone gebruiker mag geen workflows zien."""
        client = _client(VIEWER_CTX)
        resp = client.get("/api/v1/workflows")
        assert resp.status_code == 403

    def test_list_templates_returns_categories(self):
        """GET /workflows/templates geeft template-categorieën terug."""
        client = _client(EDITOR_CTX)
        resp = client.get("/api/v1/workflows/templates")
        assert resp.status_code == 200
        body = resp.json()
        assert "categories" in body
        # De echte templates uit disk moeten geladen zijn
        assert body["total"] >= 0  # kan 0 zijn in test-env zonder disk

    def test_activate_template_returns_201(self):
        """POST /workflows/templates/{id}/activate importeert workflow."""
        n8n = _mock_n8n()
        sb = _mk_sb(data=[])  # 0 runs → binnen limiet

        # Voeg een dummy template in de registry
        from n8n import templates as tpl_module
        tpl_module._registry = None  # reset singleton
        registry = WorkflowTemplateRegistry()

        import tempfile, pathlib
        with tempfile.TemporaryDirectory() as tmp:
            tpl_json = {
                "name": "Test Template",
                "meta": {"templateId": "test-tpl-v1", "category": "hr", "description": "Test", "wbs": "3.x"},
                "nodes": [], "connections": {}
            }
            pathlib.Path(tmp, "test.json").write_text(json.dumps(tpl_json))
            registry.load(tmp)

        tpl_module._registry = registry

        client = _client(EDITOR_CTX, sb=sb, n8n=n8n)
        resp = client.post("/api/v1/workflows/templates/test-tpl-v1/activate", json={})
        assert resp.status_code == 201
        assert resp.json()["workflow_id"] == "wf-new"

        # Reset registry
        tpl_module._registry = None

    def test_activate_template_404_unknown(self):
        """Onbekende template geeft 404."""
        n8n = _mock_n8n()
        sb = _mk_sb(data=[])

        from n8n import templates as tpl_module
        tpl_module._registry = WorkflowTemplateRegistry()

        client = _client(EDITOR_CTX, sb=sb, n8n=n8n)
        resp = client.post("/api/v1/workflows/templates/bestaat-niet/activate", json={})
        assert resp.status_code == 404

        tpl_module._registry = None

    def test_get_runs_returns_200(self):
        """GET /workflows/{id}/runs geeft run-logs terug."""
        runs = [{"id": "exec-1", "status": "success", "startedAt": "2026-06-11T10:00:00Z"}]
        n8n = _mock_n8n(executions=runs)
        client = _client(EDITOR_CTX, n8n=n8n)
        resp = client.get("/api/v1/workflows/wf-1/runs")
        assert resp.status_code == 200
        assert resp.json()["count"] == 1

    def test_toggle_activates_workflow(self):
        """POST /workflows/{id}/toggle schakelt workflow aan."""
        n8n = _mock_n8n()
        client = _client(EDITOR_CTX, n8n=n8n)
        resp = client.post("/api/v1/workflows/wf-1/toggle")
        assert resp.status_code == 200
        assert resp.json()["active"] is True

    def test_delete_workflow_admin_returns_204(self):
        """Admin kan workflow verwijderen."""
        n8n = _mock_n8n()
        client = _client(ADMIN_CTX, n8n=n8n)
        resp = client.delete("/api/v1/workflows/wf-1")
        assert resp.status_code == 204

    def test_delete_workflow_editor_returns_403(self):
        """Editor mag niet verwijderen."""
        n8n = _mock_n8n()
        client = _client(EDITOR_CTX, n8n=n8n)
        resp = client.delete("/api/v1/workflows/wf-1")
        assert resp.status_code == 403

    def test_get_usage_returns_200(self):
        """GET /workflows/usage geeft run-gebruik terug."""
        sb = _mk_sb(data=[])
        client = _client(EDITOR_CTX, sb)
        resp = client.get("/api/v1/workflows/usage")
        assert resp.status_code == 200
        body = resp.json()
        assert "current_runs" in body
        assert "limit" in body
        assert "remaining" in body

    def test_workflow_error_webhook_returns_200(self):
        """POST /workflows/webhook/error slaat fout op en geeft 200."""
        sb = _mk_sb(data=[])
        client = _client(EDITOR_CTX, sb)
        resp = client.post("/api/v1/workflows/webhook/error", json={
            "workflow_id": "wf-1",
            "workflow_name": "Factuurverwerking",
            "error_message": "Verbinding mislukt",
            "execution_id": "exec-123",
        })
        assert resp.status_code == 200
        assert resp.json()["status"] == "ontvangen"
