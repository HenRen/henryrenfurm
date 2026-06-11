# WBS 1A.4.7 — Extractor-registry: tenant_id → [ExtractorConfig]
from dataclasses import dataclass
from typing import Dict, List, Optional, Type

from extractors.base import BaseExtractor
from extractors.exact import ExactOnlineExtractor
from extractors.afas import AFASExtractor
from extractors.m365 import M365Extractor
from extractors.sql import SQLExtractor
from extractors.generic_api import GenericAPIExtractor

# Maps source_system string to its extractor class
_EXTRACTOR_CLASSES: Dict[str, Type[BaseExtractor]] = {
    "exact_online": ExactOnlineExtractor,
    "afas": AFASExtractor,
    "m365": M365Extractor,
    "sql": SQLExtractor,
    "api": GenericAPIExtractor,
}


@dataclass
class ExtractorConfig:
    """Configuration for one source-system connection per tenant."""

    tenant_id: str
    source_system: str          # key in _EXTRACTOR_CLASSES
    credentials: Dict[str, str]  # decrypted at call time
    enabled: bool = True
    label: Optional[str] = None  # human-readable name shown in dashboard


def get_extractor(config: ExtractorConfig) -> BaseExtractor:
    """Instantiate the correct extractor for a given config.

    Raises KeyError if source_system is unknown — callers should validate
    source_system before storing in the DB.
    """
    cls = _EXTRACTOR_CLASSES.get(config.source_system)
    if cls is None:
        raise KeyError(
            f"Onbekend bronsysteem '{config.source_system}'. "
            f"Beschikbaar: {list(_EXTRACTOR_CLASSES)}"
        )
    return cls(tenant_id=config.tenant_id, credentials=config.credentials)


def list_supported_systems() -> List[str]:
    """Return all supported source_system identifiers."""
    return list(_EXTRACTOR_CLASSES.keys())


def build_registry_from_rows(rows: List[Dict]) -> List[ExtractorConfig]:
    """Convert Supabase rows (klant_systeem_config table) to ExtractorConfig list.

    Each row must have: tenant_id, source_system, credentials (decrypted dict),
    optionally: enabled, label.
    """
    configs: List[ExtractorConfig] = []
    for row in rows:
        if not row.get("enabled", True):
            continue
        configs.append(
            ExtractorConfig(
                tenant_id=row["tenant_id"],
                source_system=row["source_system"],
                credentials=row.get("credentials", {}),
                enabled=row.get("enabled", True),
                label=row.get("label"),
            )
        )
    return configs
