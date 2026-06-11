# WBS 1A.5.1 — Document-normalizer
import re
from typing import Optional

from extractors.base import Document


_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")
_MAX_CONTENT_LENGTH = 32_000  # characters — safety cap before chunking


def normalize_document(doc: Document) -> Document:
    """Clean and normalise a raw extractor Document.

    - Strips leading/trailing whitespace
    - Collapses 3+ consecutive newlines to double newline (preserves inline spaces)
    - Removes null bytes and control characters (except \\n and \\t)
    - Truncates content beyond MAX_CONTENT_LENGTH (log warning in production)
    - Fills in a default title if missing
    """
    content = doc.content

    # Remove null bytes and ASCII control chars except \\n \\t
    content = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", content)

    # Collapse runs of 3+ newlines → double newline (keep inline spaces intact)
    content = _MULTI_NEWLINE_RE.sub("\n\n", content)

    content = content.strip()

    # Safety cap
    if len(content) > _MAX_CONTENT_LENGTH:
        content = content[:_MAX_CONTENT_LENGTH]

    title = doc.title.strip() or _derive_title(content, doc.source_system)

    return Document(
        content=content,
        source_system=doc.source_system,
        record_id=doc.record_id.strip(),
        title=title[:120],
        metadata=doc.metadata,
        extracted_at=doc.extracted_at,
    )


def _derive_title(content: str, source: str) -> str:
    """Best-effort title from first non-empty line of content."""
    first_line = next((l.strip() for l in content.splitlines() if l.strip()), "")
    if first_line:
        return first_line[:80]
    return f"Record uit {source}"
