# WBS 4.2.1–4.2.9 — Externe integraties: Jira, Azure DevOps, Confluence
"""
Bevat:
  4.2.1  JiraClient         — OAuth2/PAT auth, projects/issues/sprints API
  4.2.2  JiraClient.push_item()       — user story → Jira Issue
  4.2.3  JiraClient.index_backlog()   — backlog → RAG klant_systeem_documents
  4.2.4  AzureDevOpsClient            — PAT auth, REST API
  4.2.5  AzureDevOpsClient.push_item() — user story → Work Item
  4.2.6  AzureDevOpsClient.update_wiki() — AI-procesbeschrijving → Wiki
  4.2.7  ConfluenceClient             — API-token auth
  4.2.8  ConfluenceClient.create_page() — requirements → Confluence pagina
  4.2.9  ConfluenceClient.index_space() — docs → RAG index
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

import httpx

logger = logging.getLogger(__name__)


class ConnectorError(Exception):
    """Fout bij externe connector-aanroep."""
    def __init__(self, connector: str, status: int, message: str):
        self.connector = connector
        self.status = status
        self.message = message
        super().__init__(f"[{connector}] {status}: {message}")


# ══════════════════════════════════════════════════════════════════════════════
# 4.2.1–4.2.3 — Jira Connector
# ══════════════════════════════════════════════════════════════════════════════

class JiraClient:
    """
    Async Jira Cloud REST API client.
    Ondersteunt PAT (Bearer) en Basic (email:api_token) authenticatie.
    """

    def __init__(self, base_url: str, auth_type: str, credentials: Dict[str, str]):
        """
        Args:
            base_url:    b.v. 'https://mycompany.atlassian.net'
            auth_type:   'pat' | 'api_token'
            credentials: Voor pat: {'token': '...'};
                         Voor api_token: {'email': '...', 'api_token': '...'}
        """
        self.base_url = base_url.rstrip("/")
        self.auth_type = auth_type
        self._creds = credentials

    def _headers(self) -> Dict[str, str]:
        if self.auth_type == "pat":
            return {"Authorization": f"Bearer {self._creds['token']}",
                    "Content-Type": "application/json",
                    "Accept": "application/json"}
        # api_token: Basic auth base64(email:token)
        import base64
        token = base64.b64encode(
            f"{self._creds['email']}:{self._creds['api_token']}".encode()
        ).decode()
        return {"Authorization": f"Basic {token}",
                "Content-Type": "application/json",
                "Accept": "application/json"}

    async def health(self) -> bool:
        """Test of de Jira-verbinding werkt."""
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                r = await client.get(
                    f"{self.base_url}/rest/api/3/myself",
                    headers=self._headers()
                )
                return r.status_code == 200
        except Exception:
            return False

    async def list_projects(self) -> List[Dict[str, Any]]:
        """Haal alle toegankelijke Jira-projecten op."""
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.get(
                f"{self.base_url}/rest/api/3/project/search",
                headers=self._headers(),
                params={"maxResults": 50},
            )
            if r.status_code != 200:
                raise ConnectorError("jira", r.status_code, r.text)
            data = r.json()
            return data.get("values", [])

    async def get_project(self, project_key: str) -> Dict[str, Any]:
        """Haal details van een specifiek project op."""
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.get(
                f"{self.base_url}/rest/api/3/project/{project_key}",
                headers=self._headers(),
            )
            if r.status_code != 200:
                raise ConnectorError("jira", r.status_code, r.text)
            return r.json()

    async def get_issue(self, issue_key: str) -> Dict[str, Any]:
        """Haal een Jira issue op via key (b.v. 'PROJ-42')."""
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.get(
                f"{self.base_url}/rest/api/3/issue/{issue_key}",
                headers=self._headers(),
            )
            if r.status_code != 200:
                raise ConnectorError("jira", r.status_code, r.text)
            return r.json()

    async def push_item(
        self,
        project_key: str,
        titel: str,
        inhoud: str,
        acceptatiecriteria: List[str] = None,
        prioriteit: str = "Medium",
        labels: List[str] = None,
    ) -> str:
        """
        4.2.2 — Maak een Jira Story aan vanuit een FB-item.

        Returns:
            Jira issue key (b.v. 'PROJ-42').
        """
        description_content = [
            {
                "type": "paragraph",
                "content": [{"type": "text", "text": inhoud}],
            }
        ]

        if acceptatiecriteria:
            description_content.append({
                "type": "heading",
                "attrs": {"level": 3},
                "content": [{"type": "text", "text": "Acceptatiecriteria"}],
            })
            description_content.append({
                "type": "bulletList",
                "content": [
                    {
                        "type": "listItem",
                        "content": [{"type": "paragraph",
                                     "content": [{"type": "text", "text": ac}]}]
                    }
                    for ac in acceptatiecriteria
                ],
            })

        payload = {
            "fields": {
                "project": {"key": project_key},
                "summary": titel,
                "issuetype": {"name": "Story"},
                "priority": {"name": prioriteit},
                "labels": labels or ["ai-one", "fb"],
                "description": {
                    "type": "doc",
                    "version": 1,
                    "content": description_content,
                },
            }
        }

        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(
                f"{self.base_url}/rest/api/3/issue",
                headers=self._headers(),
                json=payload,
            )
            if r.status_code not in (200, 201):
                raise ConnectorError("jira", r.status_code, r.text)
            return r.json()["key"]

    async def list_backlog(self, project_key: str, max_results: int = 100) -> List[Dict]:
        """
        4.2.3 — Haal backlog op voor RAG-indexering.
        Geeft issues terug als [{key, summary, description, labels}].
        """
        jql = f"project={project_key} AND issuetype in (Story,Task,Bug) ORDER BY updated DESC"
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(
                f"{self.base_url}/rest/api/3/search",
                headers=self._headers(),
                json={
                    "jql": jql,
                    "maxResults": max_results,
                    "fields": ["summary", "description", "labels", "issuetype", "status"],
                },
            )
            if r.status_code != 200:
                raise ConnectorError("jira", r.status_code, r.text)
            issues = r.json().get("issues", [])
            return [
                {
                    "key": i["key"],
                    "summary": i["fields"]["summary"],
                    "description": _extract_jira_text(i["fields"].get("description")),
                    "labels": i["fields"].get("labels", []),
                    "type": i["fields"]["issuetype"]["name"],
                    "status": i["fields"]["status"]["name"],
                }
                for i in issues
            ]


def _extract_jira_text(doc: Optional[Dict]) -> str:
    """Extraheer platte tekst uit Jira Atlassian Document Format."""
    if not doc:
        return ""
    parts = []
    for node in doc.get("content", []):
        for inner in node.get("content", []):
            if inner.get("type") == "text":
                parts.append(inner.get("text", ""))
    return " ".join(parts)


# ══════════════════════════════════════════════════════════════════════════════
# 4.2.4–4.2.6 — Azure DevOps Connector
# ══════════════════════════════════════════════════════════════════════════════

class AzureDevOpsClient:
    """
    Azure DevOps REST API client via PAT authenticatie.
    Ondersteunt: Work Items, Wiki, Teams.
    """

    def __init__(self, organization: str, project: str, pat: str):
        """
        Args:
            organization: ADO org naam (b.v. 'mycompany')
            project:      ADO project naam
            pat:          Personal Access Token
        """
        self.org = organization
        self.project = project
        self._pat = pat
        self.base = f"https://dev.azure.com/{organization}"
        self.wiki_base = f"https://dev.azure.com/{organization}/{project}/_apis/wiki"

    def _headers(self) -> Dict[str, str]:
        import base64
        token = base64.b64encode(f":{self._pat}".encode()).decode()
        return {
            "Authorization": f"Basic {token}",
            "Content-Type": "application/json",
        }

    async def health(self) -> bool:
        """Test ADO-verbinding."""
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                r = await client.get(
                    f"{self.base}/_apis/projects?api-version=7.0",
                    headers=self._headers()
                )
                return r.status_code == 200
        except Exception:
            return False

    async def push_item(
        self,
        titel: str,
        inhoud: str,
        work_item_type: str = "User Story",
        tags: str = "ai-one;fb",
        prioriteit: int = 2,
    ) -> str:
        """
        4.2.5 — Maak een ADO Work Item (User Story / PBI) aan.

        Returns:
            Work item ID als string.
        """
        patch_doc = [
            {"op": "add", "path": "/fields/System.Title", "value": titel},
            {"op": "add", "path": "/fields/System.Description", "value": inhoud},
            {"op": "add", "path": "/fields/System.Tags", "value": tags},
            {"op": "add", "path": "/fields/Microsoft.VSTS.Common.Priority", "value": prioriteit},
        ]

        url = (
            f"{self.base}/{self.project}/_apis/wit/workitems/"
            f"${work_item_type.replace(' ', '%20')}?api-version=7.0"
        )

        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(
                url,
                headers={**self._headers(), "Content-Type": "application/json-patch+json"},
                json=patch_doc,
            )
            if r.status_code not in (200, 201):
                raise ConnectorError("azure_devops", r.status_code, r.text)
            return str(r.json()["id"])

    async def update_wiki(
        self,
        wiki_id: str,
        page_path: str,
        content: str,
        comment: str = "AI ONE — Automatisch bijgewerkt",
    ) -> Dict[str, Any]:
        """
        4.2.6 — Maak/bijwerk een Wiki-pagina vanuit AI-procesbeschrijving.

        Args:
            wiki_id:   Wiki identificator (naam of ID).
            page_path: Pad in wiki, b.v. '/Processen/Factuurverwerking'.
            content:   Markdown-inhoud.
        """
        url = f"{self.wiki_base}/wikis/{wiki_id}/pages?path={page_path}&api-version=7.0"

        # Probeer eerst te updaten (als pagina bestaat)
        async with httpx.AsyncClient(timeout=30) as client:
            # Haal ETag op voor bestaande pagina
            get_r = await client.get(url, headers=self._headers())
            etag = get_r.headers.get("ETag", "")

            put_headers = {**self._headers(), "Content-Type": "application/json"}
            if etag:
                put_headers["If-Match"] = etag

            r = await client.put(
                url,
                headers=put_headers,
                json={"content": content, "comment": comment},
            )
            if r.status_code not in (200, 201):
                raise ConnectorError("azure_devops", r.status_code, r.text)
            return r.json()

    async def list_work_items(
        self,
        work_item_type: str = "User Story",
        max_results: int = 100,
    ) -> List[Dict[str, Any]]:
        """Haal werk items op voor RAG-indexering."""
        wiql = {
            "query": (
                f"SELECT [System.Id],[System.Title],[System.Description],"
                f"[System.State],[System.Tags] FROM WorkItems "
                f"WHERE [System.TeamProject] = '{self.project}' "
                f"AND [System.WorkItemType] = '{work_item_type}' "
                f"ORDER BY [System.ChangedDate] DESC"
            )
        }

        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(
                f"{self.base}/{self.project}/_apis/wit/wiql?api-version=7.0&$top={max_results}",
                headers=self._headers(),
                json=wiql,
            )
            if r.status_code != 200:
                raise ConnectorError("azure_devops", r.status_code, r.text)

            ids = [str(wi["id"]) for wi in r.json().get("workItems", [])]
            if not ids:
                return []

            # Batch-ophalen van details
            batch_r = await client.get(
                f"{self.base}/_apis/wit/workitems?ids={','.join(ids)}&api-version=7.0"
                f"&fields=System.Title,System.Description,System.State,System.Tags",
                headers=self._headers(),
            )
            if batch_r.status_code != 200:
                return []

            return [
                {
                    "id": str(wi["id"]),
                    "title": wi["fields"].get("System.Title", ""),
                    "description": wi["fields"].get("System.Description", ""),
                    "state": wi["fields"].get("System.State", ""),
                    "tags": wi["fields"].get("System.Tags", ""),
                }
                for wi in batch_r.json().get("value", [])
            ]


# ══════════════════════════════════════════════════════════════════════════════
# 4.2.7–4.2.9 — Confluence Connector
# ══════════════════════════════════════════════════════════════════════════════

class ConfluenceClient:
    """
    Confluence Cloud REST API client via API-token authenticatie.
    """

    def __init__(self, base_url: str, email: str, api_token: str):
        """
        Args:
            base_url:  b.v. 'https://mycompany.atlassian.net/wiki'
            email:     Atlassian account email
            api_token: Confluence API token
        """
        self.base_url = base_url.rstrip("/")
        self._email = email
        self._token = api_token

    def _headers(self) -> Dict[str, str]:
        import base64
        token = base64.b64encode(f"{self._email}:{self._token}".encode()).decode()
        return {
            "Authorization": f"Basic {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    async def health(self) -> bool:
        """Test Confluence-verbinding."""
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                r = await client.get(
                    f"{self.base_url}/rest/api/user/current",
                    headers=self._headers()
                )
                return r.status_code == 200
        except Exception:
            return False

    async def create_page(
        self,
        space_key: str,
        titel: str,
        inhoud_html: str,
        parent_id: Optional[str] = None,
    ) -> str:
        """
        4.2.8 — Maak een Confluence-pagina aan met AI-gegenereerde requirements.

        Returns:
            Page ID als string.
        """
        payload: Dict[str, Any] = {
            "type": "page",
            "title": titel,
            "space": {"key": space_key},
            "body": {
                "storage": {
                    "value": inhoud_html,
                    "representation": "storage",
                }
            },
        }
        if parent_id:
            payload["ancestors"] = [{"id": parent_id}]

        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(
                f"{self.base_url}/rest/api/content",
                headers=self._headers(),
                json=payload,
            )
            if r.status_code not in (200, 201):
                raise ConnectorError("confluence", r.status_code, r.text)
            return str(r.json()["id"])

    async def update_page(
        self,
        page_id: str,
        titel: str,
        inhoud_html: str,
        versie: int = 1,
    ) -> None:
        """Bijwerk een bestaande Confluence-pagina."""
        payload = {
            "type": "page",
            "title": titel,
            "version": {"number": versie},
            "body": {
                "storage": {
                    "value": inhoud_html,
                    "representation": "storage",
                }
            },
        }

        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.put(
                f"{self.base_url}/rest/api/content/{page_id}",
                headers=self._headers(),
                json=payload,
            )
            if r.status_code not in (200, 204):
                raise ConnectorError("confluence", r.status_code, r.text)

    async def get_page(self, page_id: str) -> Dict[str, Any]:
        """Haal een Confluence-pagina op inclusief body."""
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.get(
                f"{self.base_url}/rest/api/content/{page_id}?expand=body.storage,version",
                headers=self._headers(),
            )
            if r.status_code != 200:
                raise ConnectorError("confluence", r.status_code, r.text)
            return r.json()

    async def list_space_pages(
        self,
        space_key: str,
        max_results: int = 100,
    ) -> List[Dict[str, Any]]:
        """
        4.2.9 — Haal pagina's op voor RAG-indexering.
        Returns list van {id, title, body}.
        """
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.get(
                f"{self.base_url}/rest/api/content",
                headers=self._headers(),
                params={
                    "spaceKey": space_key,
                    "type": "page",
                    "expand": "body.storage",
                    "limit": max_results,
                },
            )
            if r.status_code != 200:
                raise ConnectorError("confluence", r.status_code, r.text)

            results = r.json().get("results", [])
            return [
                {
                    "id": p["id"],
                    "title": p["title"],
                    "body": _strip_html(p.get("body", {}).get("storage", {}).get("value", "")),
                }
                for p in results
            ]


def _strip_html(html: str) -> str:
    """Verwijder HTML-tags voor platte tekst (voor RAG-indexering)."""
    import re
    return re.sub(r"<[^>]+>", " ", html).strip()


# ══════════════════════════════════════════════════════════════════════════════
# Factory — bouw connector vanuit db-record
# ══════════════════════════════════════════════════════════════════════════════

def build_connector(connector_record: Dict[str, Any]):
    """
    4.2.10 — Bouw de juiste connector op basis van fb_connectors-record.

    Returns:
        JiraClient | AzureDevOpsClient | ConfluenceClient
    """
    ctype = connector_record["type"]
    base_url = connector_record["base_url"]
    creds = connector_record.get("credentials", {})

    if ctype == "jira":
        return JiraClient(base_url, connector_record["auth_type"], creds)
    elif ctype == "azure_devops":
        return AzureDevOpsClient(
            organization=creds.get("organization", ""),
            project=connector_record.get("ado_project", creds.get("project", "")),
            pat=creds.get("pat", ""),
        )
    elif ctype == "confluence":
        return ConfluenceClient(
            base_url=base_url,
            email=creds.get("email", ""),
            api_token=creds.get("api_token", ""),
        )
    else:
        raise ValueError(f"Onbekend connector-type: {ctype}")
