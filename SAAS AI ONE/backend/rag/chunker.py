# WBS 1A.5.2 — Chunking-strategie voor gestructureerde data
from dataclasses import dataclass, field
from typing import Any, Dict, List

import tiktoken

from extractors.base import Document

_ENCODING = tiktoken.get_encoding("cl100k_base")
_MAX_TOKENS = 512    # nomic-embed-text context window is 8192 but 512 is optimal for retrieval
_OVERLAP_TOKENS = 64 # overlap to preserve context across chunk boundaries


@dataclass
class Chunk:
    """One indexable unit — maps back to its source Document."""
    content: str
    source_system: str
    record_id: str
    chunk_index: int
    title: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)


def chunk_document(doc: Document) -> List[Chunk]:
    """Split a Document into retrieval-optimal Chunks.

    Strategy depends on source_system:
    - ERP records (exact_online, afas): one chunk per logical record group
      (the record is usually short enough — but we still cap at MAX_TOKENS)
    - SQL rows: one chunk per row (already done by extractor)
    - M365 files/emails: split at \\n\\n paragraph boundaries, then token-cap
    - Generic API: token-based sliding window
    """
    content = doc.content
    if doc.source_system in ("exact_online", "afas", "sql"):
        return _chunk_structured(doc, content)
    else:
        return _chunk_sliding_window(doc, content)


def _chunk_structured(doc: Document, content: str) -> List[Chunk]:
    """For ERP-style records: split on double newline (field groups), then cap."""
    # ERP content is "field: value\nfield: value\n..." — group by blank lines
    groups = [g.strip() for g in content.split("\n\n") if g.strip()]

    chunks: List[Chunk] = []
    current_parts: List[str] = []
    current_tokens = 0
    chunk_idx = 0

    for group in groups:
        group_tokens = len(_ENCODING.encode(group))
        if current_tokens + group_tokens > _MAX_TOKENS and current_parts:
            chunks.append(_make_chunk(doc, "\n\n".join(current_parts), chunk_idx))
            chunk_idx += 1
            # Keep last group as overlap context
            current_parts = current_parts[-1:]
            current_tokens = len(_ENCODING.encode(current_parts[0])) if current_parts else 0

        current_parts.append(group)
        current_tokens += group_tokens

    if current_parts:
        chunks.append(_make_chunk(doc, "\n\n".join(current_parts), chunk_idx))

    return chunks or [_make_chunk(doc, content, 0)]


def _chunk_sliding_window(doc: Document, content: str) -> List[Chunk]:
    """Token-based sliding window with overlap — for free text (emails, files)."""
    tokens = _ENCODING.encode(content)
    if len(tokens) <= _MAX_TOKENS:
        return [_make_chunk(doc, content, 0)]

    chunks: List[Chunk] = []
    start = 0
    idx = 0
    while start < len(tokens):
        end = min(start + _MAX_TOKENS, len(tokens))
        chunk_tokens = tokens[start:end]
        chunk_text = _ENCODING.decode(chunk_tokens)
        chunks.append(_make_chunk(doc, chunk_text, idx))
        idx += 1
        start += _MAX_TOKENS - _OVERLAP_TOKENS

    return chunks


def _make_chunk(doc: Document, content: str, index: int) -> Chunk:
    return Chunk(
        content=content,
        source_system=doc.source_system,
        record_id=doc.record_id,
        chunk_index=index,
        title=doc.title,
        metadata={**doc.metadata, "chunk_index": index},
    )
