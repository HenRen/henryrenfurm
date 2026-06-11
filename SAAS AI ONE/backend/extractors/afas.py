# WBS 1A.4.3 — Extractor: AFAS (REST API / GetConnector)
# AFAS uses App Connector auth: base64-encoded token in a custom header
import base64
from datetime import datetime
from typing import Dict, List, Optional

import httpx

from extractors.base import BaseExtractor, Document, ExtractionError

# Default GetConnectors — klant determines which are enabled
_CONNECTORS: Dict[str, str] = {
    "Profit_employees":       "Medewerker",
    "Profit_leave_requests":  "Verlofaanvraag",
    "Profit_projects":        "Project",
    "Profit_hours":           "Uren",
    "Profit_invoices":        "Factuur",
}


def _afas_auth_header(app_token: str) -> str:
    """AFAS expects: AfasToken <Base64(AfasToken:<token>)>"""
    raw = f"<token><version>1</version><data>{app_token}</data></token>"
    encoded = base64.b64encode(raw.encode()).decode()
    return f"AfasToken {encoded}"


class AFASExtractor(BaseExtractor):
    """Extracts medewerkers, verlof, projecten, uren and facturen from AFAS."""

    @property
    def source_system(self) -> str:
        return "afas"

    def _required(self, key: str) -> str:
        val = self._credentials.get(key)
        if not val:
            raise ExtractionError(f"AFAS: ontbrekende credential '{key}'")
        return val

    def _base_url(self) -> str:
        env_nr = self._required("environment_nr")
        return f"https://{env_nr}.rest.afas.online/profitrestservices"

    async def test_connection(self) -> bool:
        url = f"{self._base_url()}/connectors"
        headers = {
            "Authorization": _afas_auth_header(self._required("app_token")),
            "Content-Type": "application/json",
        }
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(url, headers=headers)
        if resp.is_error:
            raise ExtractionError(
                f"AFAS verbindingstest mislukt: {resp.status_code} {resp.text[:200]}"
            )
        return True

    async def _fetch_connector(
        self,
        client: httpx.AsyncClient,
        connector: str,
        since: Optional[datetime],
    ) -> List[Dict]:
        url = f"{self._base_url()}/connectors/{connector}"
        headers = {
            "Authorization": _afas_auth_header(self._required("app_token")),
            "Content-Type": "application/json",
        }
        params: Dict = {"take": 1000, "skip": 0}
        if since:
            # AFAS filterwhere uses SQL-like syntax
            iso = since.strftime("%Y-%m-%dT%H:%M:%S")
            params["filterfieldids"] = "Mutatiedatum"
            params["filtervalues"] = iso
            params["operatortypes"] = "4"  # greater than

        records: List[Dict] = []
        while True:
            resp = await client.get(url, params=params, headers=headers)
            if resp.is_error:
                break
            body = resp.json()
            rows = body.get("rows", [])
            records.extend(rows)
            if len(rows) < params["take"]:
                break
            params["skip"] += params["take"]

        return records

    @staticmethod
    def _row_to_document(row: Dict, label: str) -> Optional[Document]:
        parts = [f"{k}: {v}" for k, v in row.items() if v is not None and v != ""]
        if not parts:
            return None
        record_id = str(
            row.get("Medewerker") or row.get("ProjectCode") or row.get("FaktuurNr") or parts[0][:40]
        )
        title = str(row.get("Naam") or row.get("Omschrijving") or row.get("ProjectNaam") or label)
        return Document(
            content="\n".join(parts),
            source_system="afas",
            record_id=record_id,
            title=f"{label}: {title}"[:120],
            metadata={"connector": label, "raw": row},
        )

    async def extract(self) -> List[Document]:
        return await self._extract_since(None)

    async def extract_delta(self, since: Optional[datetime] = None) -> List[Document]:
        return await self._extract_since(since)

    async def _extract_since(self, since: Optional[datetime]) -> List[Document]:
        documents: List[Document] = []
        enabled = self._credentials.get("connectors", "").split(",")
        connectors_to_use = (
            {k: v for k, v in _CONNECTORS.items() if k in enabled}
            if enabled and enabled != [""]
            else _CONNECTORS
        )

        async with httpx.AsyncClient(timeout=30.0) as client:
            for connector, label in connectors_to_use.items():
                rows = await self._fetch_connector(client, connector, since)
                for row in rows:
                    doc = self._row_to_document(row, label)
                    if doc:
                        documents.append(doc)

        return documents
