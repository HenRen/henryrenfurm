# WBS 1A.4.1 — BaseExtractor abstracte klasse + Document dataclass
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional


class ExtractionError(Exception):
    """Raised when an extractor fails to connect or retrieve data."""


@dataclass
class Document:
    """Normalised unit of content extracted from a source system.

    After extraction every record becomes a Document.
    The RAG pipeline receives only Documents — source-system details stay here.
    """

    content: str
    source_system: str   # 'exact_online' | 'afas' | 'm365' | 'sql' | 'api'
    record_id: str       # unique key within the source system
    title: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)
    extracted_at: datetime = field(default_factory=datetime.utcnow)

    def __post_init__(self) -> None:
        if not self.content.strip():
            raise ValueError("Document.content may not be empty")
        if not self.record_id.strip():
            raise ValueError("Document.record_id may not be empty")


class BaseExtractor(ABC):
    """Abstract base class for all source-system extractors.

    Each concrete extractor handles one source system (Exact Online, AFAS,
    Microsoft 365, SQL, or a generic REST API). All extractors share the same
    interface so the pipeline can treat them uniformly.

    Credentials are always decrypted by the caller before being passed here —
    this class never touches encrypted storage.
    """

    def __init__(self, tenant_id: str, credentials: Dict[str, str]) -> None:
        self.tenant_id = tenant_id
        self._credentials = credentials

    @property
    @abstractmethod
    def source_system(self) -> str:
        """Stable identifier string for this system (used in DB + UI)."""

    @abstractmethod
    async def test_connection(self) -> bool:
        """Verify that the stored credentials are valid.

        Returns True on success, raises ExtractionError with a descriptive
        message on failure (never silently returns False).
        """

    @abstractmethod
    async def extract(self) -> List[Document]:
        """Retrieve all records and return them as Document objects.

        Implementors should:
        - Paginate transparently (don't expose pagination to callers)
        - Convert every record to a Document with meaningful content + metadata
        - Raise ExtractionError on network/auth failures (not on empty results)
        """

    async def extract_delta(
        self, since: Optional[datetime] = None
    ) -> List[Document]:
        """Return only records modified after `since`.

        Default: falls back to full extract (override for efficiency).
        Extractors that support native delta queries should override this.
        """
        return await self.extract()
