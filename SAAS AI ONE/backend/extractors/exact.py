# WBS 1A.4.2 — Extractor: Exact Online
# Uses the Exact Online REST API v1 (OAuth2 — client_credentials or refresh token)
from datetime import datetime
from typing import Dict, List, Optional

import httpx

from extractors.base import BaseExtractor, Document, ExtractionError

_BASE_URL = "https://start.exactonline.nl/api/v1"
_TOKEN_URL = "https://start.exactonline.nl/api/oauth2/token"

# Fields fetched per endpoint — keep minimal to reduce API quota usage
_ENDPOINTS: Dict[str, Dict] = {
    "salesorders": {
        "select": "OrderID,OrderNumber,Description,OrderDate,AmountDC,CustomerName,StatusDescription",
        "label": "Verkooporder",
    },
    "invoices/salesinvoices": {
        "select": "InvoiceID,InvoiceNumber,Description,InvoiceDate,AmountDC,OrderedBy,StatusDescription",
        "label": "Factuur",
    },
    "crm/accounts": {
        "select": "ID,Name,Email,Phone,City,CountryName,StatusDescription",
        "label": "Relatie",
    },
    "financialtransactions/transactions": {
        "select": "ID,TransactionType,Description,Date,AmountDC,GLAccountDescription",
        "label": "Transactie",
        "top": 500,  # limit large datasets
    },
}


class ExactOnlineExtractor(BaseExtractor):
    """Extracts sales orders, invoices, accounts and financial transactions."""

    @property
    def source_system(self) -> str:
        return "exact_online"

    def _required(self, key: str) -> str:
        val = self._credentials.get(key)
        if not val:
            raise ExtractionError(f"Exact Online: ontbrekende credential '{key}'")
        return val

    async def _get_access_token(self, client: httpx.AsyncClient) -> str:
        """Exchange refresh_token for a new access_token."""
        resp = await client.post(
            _TOKEN_URL,
            data={
                "grant_type": "refresh_token",
                "refresh_token": self._required("refresh_token"),
                "client_id": self._required("client_id"),
                "client_secret": self._required("client_secret"),
            },
        )
        if resp.is_error:
            raise ExtractionError(
                f"Exact Online auth mislukt: {resp.status_code} {resp.text[:200]}"
            )
        return resp.json()["access_token"]

    async def test_connection(self) -> bool:
        async with httpx.AsyncClient(timeout=15.0) as client:
            token = await self._get_access_token(client)
            division = self._required("division")
            resp = await client.get(
                f"{_BASE_URL}/{division}/current/Me",
                headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
            )
            if resp.is_error:
                raise ExtractionError(
                    f"Exact Online verbindingstest mislukt: {resp.status_code}"
                )
        return True

    async def _fetch_endpoint(
        self,
        client: httpx.AsyncClient,
        token: str,
        division: str,
        endpoint: str,
        config: Dict,
        since: Optional[datetime] = None,
    ) -> List[Dict]:
        """Fetch all pages for one endpoint."""
        url = f"{_BASE_URL}/{division}/{endpoint}"
        params = {
            "$select": config["select"],
            "$top": config.get("top", 1000),
            "$format": "json",
        }
        if since:
            iso = since.strftime("%Y-%m-%dT%H:%M:%S")
            # Most Exact endpoints support $filter on Modified or Date
            params["$filter"] = f"Modified gt datetime'{iso}'"

        headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
        records: List[Dict] = []

        while url:
            resp = await client.get(url, params=params, headers=headers)
            if resp.is_error:
                # Log and continue — don't abort the whole extraction
                break
            body = resp.json().get("d", {})
            results = body.get("results", [])
            records.extend(results)
            # Follow @odata.nextLink for pagination
            url = body.get("__next")
            params = {}  # nextLink already includes all params

        return records

    @staticmethod
    def _record_to_document(
        record: Dict, label: str, source: str
    ) -> Optional[Document]:
        """Convert one API record to a Document. Returns None if no content."""
        parts = []
        for key, val in record.items():
            if key.startswith("__") or val is None or val == "":
                continue
            parts.append(f"{key}: {val}")
        if not parts:
            return None
        # Use first ID-like field as record_id
        record_id = str(
            record.get("ID") or record.get("OrderID") or record.get("InvoiceID") or ""
        )
        title = str(
            record.get("Description") or record.get("Name") or record.get("InvoiceNumber") or label
        )
        return Document(
            content="\n".join(parts),
            source_system=source,
            record_id=record_id or parts[0][:40],
            title=f"{label}: {title}"[:120],
            metadata={"endpoint": label, "raw": record},
        )

    async def extract(self) -> List[Document]:
        return await self._extract_since(None)

    async def extract_delta(self, since: Optional[datetime] = None) -> List[Document]:
        return await self._extract_since(since)

    async def _extract_since(self, since: Optional[datetime]) -> List[Document]:
        division = self._required("division")
        documents: List[Document] = []

        async with httpx.AsyncClient(timeout=30.0) as client:
            token = await self._get_access_token(client)
            for endpoint, config in _ENDPOINTS.items():
                records = await self._fetch_endpoint(
                    client, token, division, endpoint, config, since
                )
                for rec in records:
                    doc = self._record_to_document(rec, config["label"], self.source_system)
                    if doc:
                        documents.append(doc)

        return documents
