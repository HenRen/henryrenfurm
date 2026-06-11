# WBS 1A.4.6 — Extractor: generieke REST API via YAML-configuratie
# Klant configureert endpoints in api_config.yaml — geen Python code nodig
from datetime import datetime
from typing import Any, Dict, List, Optional

import httpx
import yaml

from extractors.base import BaseExtractor, Document, ExtractionError

# ── YAML schema (example) ─────────────────────────────────────────────────────
# base_url: https://api.example.com/v1
# auth:
#   type: bearer            # bearer | basic | api_key
#   token: ${API_TOKEN}     # env var substitution supported
# endpoints:
#   - path: /orders
#     label: Bestelling
#     record_id_field: id
#     title_field: reference
#     pagination:
#       type: page           # page | offset | cursor
#       page_param: page
#       size_param: per_page
#       size: 100
#   - path: /customers
#     label: Klant
#     record_id_field: id
#     title_field: name
# ─────────────────────────────────────────────────────────────────────────────


def _resolve_env(value: str) -> str:
    """Substitute ${VAR} patterns with environment variables."""
    import os, re
    return re.sub(r"\$\{([^}]+)\}", lambda m: os.environ.get(m.group(1), m.group(0)), value)


class GenericAPIExtractor(BaseExtractor):
    """Extracts from any REST API described in a YAML config string."""

    @property
    def source_system(self) -> str:
        return "api"

    def _load_config(self) -> Dict:
        raw = self._credentials.get("api_config_yaml", "")
        if not raw:
            raise ExtractionError("Generieke API: geen api_config_yaml opgegeven")
        try:
            return yaml.safe_load(raw)
        except yaml.YAMLError as exc:
            raise ExtractionError(f"Generieke API: YAML parsefout: {exc}") from exc

    def _build_headers(self, auth: Dict) -> Dict[str, str]:
        auth_type = auth.get("type", "bearer")
        if auth_type == "bearer":
            return {"Authorization": f"Bearer {_resolve_env(auth.get('token', ''))}"}
        if auth_type == "basic":
            import base64
            creds = base64.b64encode(
                f"{_resolve_env(auth.get('username',''))}:{_resolve_env(auth.get('password',''))}".encode()
            ).decode()
            return {"Authorization": f"Basic {creds}"}
        if auth_type == "api_key":
            header_name = auth.get("header", "X-API-Key")
            return {header_name: _resolve_env(auth.get("key", ""))}
        return {}

    async def test_connection(self) -> bool:
        config = self._load_config()
        base_url = _resolve_env(config.get("base_url", ""))
        headers = self._build_headers(config.get("auth", {}))
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(base_url, headers=headers)
        if resp.status_code >= 500:
            raise ExtractionError(f"Generieke API verbindingstest mislukt: {resp.status_code}")
        return True

    async def _fetch_endpoint(
        self,
        client: httpx.AsyncClient,
        base_url: str,
        headers: Dict,
        ep_config: Dict,
    ) -> List[Dict]:
        path = ep_config.get("path", "")
        pagination = ep_config.get("pagination", {})
        pag_type = pagination.get("type", "none")
        records: List[Dict] = []

        if pag_type == "page":
            page = 1
            size = pagination.get("size", 100)
            while True:
                params = {
                    pagination.get("page_param", "page"): page,
                    pagination.get("size_param", "per_page"): size,
                }
                resp = await client.get(f"{base_url}{path}", params=params, headers=headers)
                if resp.is_error:
                    break
                items = resp.json()
                if isinstance(items, dict):
                    items = items.get("data") or items.get("results") or items.get("items") or []
                if not items:
                    break
                records.extend(items)
                if len(items) < size:
                    break
                page += 1

        elif pag_type == "cursor":
            cursor = None
            while True:
                params: Dict[str, Any] = {}
                if cursor:
                    params[pagination.get("cursor_param", "cursor")] = cursor
                resp = await client.get(f"{base_url}{path}", params=params, headers=headers)
                if resp.is_error:
                    break
                body = resp.json()
                items = body.get("data") or body.get("results") or []
                records.extend(items)
                cursor = body.get("next_cursor") or body.get("cursor")
                if not cursor:
                    break

        else:
            resp = await client.get(f"{base_url}{path}", headers=headers)
            if not resp.is_error:
                items = resp.json()
                if isinstance(items, list):
                    records.extend(items)
                elif isinstance(items, dict):
                    records.extend(items.get("data") or items.get("results") or [])

        return records

    @staticmethod
    def _item_to_document(
        item: Dict,
        label: str,
        record_id_field: str,
        title_field: str,
        source: str,
    ) -> Optional[Document]:
        parts = [f"{k}: {v}" for k, v in item.items() if v is not None]
        if not parts:
            return None
        record_id = str(item.get(record_id_field, parts[0][:40]))
        title = str(item.get(title_field, label))
        return Document(
            content="\n".join(parts),
            source_system=source,
            record_id=record_id,
            title=f"{label}: {title}"[:120],
            metadata={"endpoint": label},
        )

    async def extract(self) -> List[Document]:
        config = self._load_config()
        base_url = _resolve_env(config.get("base_url", ""))
        headers = self._build_headers(config.get("auth", {}))
        documents: List[Document] = []

        async with httpx.AsyncClient(timeout=30.0) as client:
            for ep in config.get("endpoints", []):
                items = await self._fetch_endpoint(client, base_url, headers, ep)
                for item in items:
                    doc = self._item_to_document(
                        item,
                        ep.get("label", "Record"),
                        ep.get("record_id_field", "id"),
                        ep.get("title_field", "name"),
                        self.source_system,
                    )
                    if doc:
                        documents.append(doc)

        return documents
