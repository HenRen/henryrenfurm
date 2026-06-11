# WBS 1A.4.4 — Extractor: Microsoft 365 (SharePoint + Exchange)
# Uses Microsoft Graph API with MSAL OAuth2 (client credentials flow)
from datetime import datetime
from typing import Dict, List, Optional

import httpx
import msal

from extractors.base import BaseExtractor, Document, ExtractionError

_GRAPH_BASE = "https://graph.microsoft.com/v1.0"
_SCOPES = ["https://graph.microsoft.com/.default"]


class M365Extractor(BaseExtractor):
    """Extracts SharePoint documents, Exchange emails and calendar events."""

    @property
    def source_system(self) -> str:
        return "m365"

    def _required(self, key: str) -> str:
        val = self._credentials.get(key)
        if not val:
            raise ExtractionError(f"M365: ontbrekende credential '{key}'")
        return val

    def _get_token(self) -> str:
        app = msal.ConfidentialClientApplication(
            client_id=self._required("client_id"),
            client_credential=self._required("client_secret"),
            authority=f"https://login.microsoftonline.com/{self._required('tenant_id')}",
        )
        result = app.acquire_token_for_client(scopes=_SCOPES)
        if "access_token" not in result:
            raise ExtractionError(
                f"M365 auth mislukt: {result.get('error_description', result.get('error'))}"
            )
        return result["access_token"]

    async def test_connection(self) -> bool:
        token = self._get_token()
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                f"{_GRAPH_BASE}/organization",
                headers={"Authorization": f"Bearer {token}"},
            )
        if resp.is_error:
            raise ExtractionError(f"M365 verbindingstest mislukt: {resp.status_code}")
        return True

    # ── SharePoint ────────────────────────────────────────────────

    async def _fetch_sharepoint_files(
        self,
        client: httpx.AsyncClient,
        token: str,
        since: Optional[datetime],
    ) -> List[Document]:
        site_id = self._credentials.get("sharepoint_site_id", "")
        if not site_id:
            return []

        url = f"{_GRAPH_BASE}/sites/{site_id}/drive/root/children"
        headers = {"Authorization": f"Bearer {token}"}
        docs: List[Document] = []

        while url:
            resp = await client.get(url, headers=headers)
            if resp.is_error:
                break
            body = resp.json()
            for item in body.get("value", []):
                if item.get("file"):  # is a file, not a folder
                    modified = item.get("lastModifiedDateTime", "")
                    if since and modified:
                        from datetime import timezone
                        mod_dt = datetime.fromisoformat(modified.rstrip("Z")).replace(
                            tzinfo=timezone.utc
                        )
                        if mod_dt <= since.replace(tzinfo=timezone.utc):
                            continue
                    docs.append(
                        Document(
                            content=f"Bestand: {item['name']}\nGrootte: {item.get('size',0)} bytes\nLaatst gewijzigd: {modified}\nWebURL: {item.get('webUrl','')}",
                            source_system=self.source_system,
                            record_id=item["id"],
                            title=item["name"],
                            metadata={"type": "sharepoint_file", "mime": item.get("file", {}).get("mimeType", "")},
                        )
                    )
            url = body.get("@odata.nextLink")

        return docs

    # ── Exchange ──────────────────────────────────────────────────

    async def _fetch_emails(
        self,
        client: httpx.AsyncClient,
        token: str,
        since: Optional[datetime],
    ) -> List[Document]:
        user = self._credentials.get("mailbox_user", "")
        if not user:
            return []

        params: Dict = {
            "$select": "id,subject,from,toRecipients,bodyPreview,receivedDateTime,isRead",
            "$top": 50,
            "$orderby": "receivedDateTime desc",
        }
        if since:
            iso = since.strftime("%Y-%m-%dT%H:%M:%SZ")
            params["$filter"] = f"receivedDateTime ge {iso}"

        url = f"{_GRAPH_BASE}/users/{user}/messages"
        headers = {"Authorization": f"Bearer {token}"}
        docs: List[Document] = []

        resp = await client.get(url, params=params, headers=headers)
        if resp.is_error:
            return []

        for msg in resp.json().get("value", []):
            sender = msg.get("from", {}).get("emailAddress", {}).get("address", "onbekend")
            docs.append(
                Document(
                    content=f"Van: {sender}\nOnderwerp: {msg.get('subject','')}\nDatum: {msg.get('receivedDateTime','')}\nVoorvertoning: {msg.get('bodyPreview','')}",
                    source_system=self.source_system,
                    record_id=msg["id"],
                    title=f"E-mail: {msg.get('subject','(geen onderwerp)')}",
                    metadata={"type": "email", "sender": sender},
                )
            )
        return docs

    async def extract(self) -> List[Document]:
        return await self._extract_since(None)

    async def extract_delta(self, since: Optional[datetime] = None) -> List[Document]:
        return await self._extract_since(since)

    async def _extract_since(self, since: Optional[datetime]) -> List[Document]:
        token = self._get_token()
        docs: List[Document] = []
        async with httpx.AsyncClient(timeout=30.0) as client:
            docs.extend(await self._fetch_sharepoint_files(client, token, since))
            docs.extend(await self._fetch_emails(client, token, since))
        return docs
