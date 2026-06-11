# WBS 3.1.1 + 3.1.2 — n8n workspace management client
"""
N8nClient — async HTTP-wrapper rondom de n8n REST API.

Ondersteunt:
  - Workflow CRUD (list, get, create, activate, deactivate, delete)
  - Template import (JSON → workflow)
  - Execution logs (laatste N runs per workflow)
  - Webhook-trigger via n8n REST

n8n API docs: https://docs.n8n.io/api/

Authenticatie: n8n API key (X-N8N-API-KEY header)
Elke tenant heeft eigen subdomain: https://{tenant_slug}.n8n.ai-one.nl
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

import httpx

logger = logging.getLogger(__name__)

_DEFAULT_TIMEOUT = 30.0


class N8nApiError(Exception):
    def __init__(self, status: int, message: str):
        self.status = status
        super().__init__(f"n8n API [{status}]: {message}")


class N8nClient:
    """
    Async wrapper rondom de n8n REST API.

    Gebruik:
        client = N8nClient(base_url="https://n8n.ai-one.nl", api_key="...")
        workflows = await client.list_workflows()
    """

    def __init__(self, base_url: str, api_key: str, timeout: float = _DEFAULT_TIMEOUT):
        self._base_url = base_url.rstrip("/")
        self._headers = {
            "X-N8N-API-KEY": api_key,
            "Content-Type": "application/json",
        }
        self._timeout = timeout

    async def _request(self, method: str, path: str, **kwargs) -> Any:
        url = f"{self._base_url}/api/v1{path}"
        async with httpx.AsyncClient(timeout=self._timeout) as http:
            resp = await http.request(method, url, headers=self._headers, **kwargs)
        if not resp.is_success:
            raise N8nApiError(resp.status_code, resp.text[:300])
        if resp.content:
            return resp.json()
        return {}

    # ── Workflows ─────────────────────────────────────────────────────────────

    async def list_workflows(self, active_only: bool = False) -> List[Dict]:
        """Geeft alle workflows terug (optioneel alleen actieve)."""
        data = await self._request("GET", "/workflows")
        workflows = data.get("data", [])
        if active_only:
            workflows = [w for w in workflows if w.get("active")]
        return workflows

    async def get_workflow(self, workflow_id: str) -> Dict:
        """Haal één workflow op."""
        return await self._request("GET", f"/workflows/{workflow_id}")

    async def create_workflow(self, workflow_json: Dict) -> Dict:
        """Importeer een nieuwe workflow via JSON (template-import)."""
        return await self._request("POST", "/workflows", json=workflow_json)

    async def activate_workflow(self, workflow_id: str) -> Dict:
        """Activeer een workflow (start triggers)."""
        return await self._request("PATCH", f"/workflows/{workflow_id}", json={"active": True})

    async def deactivate_workflow(self, workflow_id: str) -> Dict:
        """Deactiveer een workflow."""
        return await self._request("PATCH", f"/workflows/{workflow_id}", json={"active": False})

    async def delete_workflow(self, workflow_id: str) -> None:
        """Verwijder een workflow."""
        await self._request("DELETE", f"/workflows/{workflow_id}")

    async def update_workflow(self, workflow_id: str, workflow_json: Dict) -> Dict:
        """Overschrijf een workflow."""
        return await self._request("PUT", f"/workflows/{workflow_id}", json=workflow_json)

    # ── Executions (run-logs) ─────────────────────────────────────────────────

    async def list_executions(
        self,
        workflow_id: Optional[str] = None,
        limit: int = 50,
        status: Optional[str] = None,  # 'success' | 'error' | 'waiting'
    ) -> List[Dict]:
        """Geeft de laatste N executions terug (optioneel per workflow + status)."""
        params: Dict = {"limit": limit, "includeData": "false"}
        if workflow_id:
            params["workflowId"] = workflow_id
        if status:
            params["status"] = status
        data = await self._request("GET", "/executions", params=params)
        return data.get("data", [])

    async def get_execution(self, execution_id: str) -> Dict:
        """Haal één execution op (inclusief run-data)."""
        return await self._request("GET", f"/executions/{execution_id}")

    # ── Credentials ──────────────────────────────────────────────────────────

    async def list_credentials(self) -> List[Dict]:
        """Geeft alle credential-namen terug (geen secrets)."""
        data = await self._request("GET", "/credentials")
        return data.get("data", [])

    async def create_credential(self, name: str, cred_type: str, data: Dict) -> Dict:
        """Maak een nieuwe credential aan (b.v. OpenAI API key)."""
        return await self._request("POST", "/credentials", json={
            "name": name, "type": cred_type, "data": data,
        })

    # ── Health ────────────────────────────────────────────────────────────────

    async def health(self) -> bool:
        """Retourneert True als n8n bereikbaar is."""
        try:
            await self._request("GET", "/workflows?limit=1")
            return True
        except Exception:
            return False


def make_n8n_client(tenant_slug: str, settings) -> N8nClient:
    """
    Fabrieks-functie die een N8nClient maakt voor een specifieke tenant.
    n8n-base-url per tenant: https://{tenant_slug}.n8n.{domain}
    Of single-instance: 1 n8n instance, namespace via tags.
    """
    base_url = getattr(settings, "n8n_base_url", "http://localhost:5678")
    api_key  = getattr(settings, "n8n_api_key",  "")
    return N8nClient(base_url=base_url, api_key=api_key)
