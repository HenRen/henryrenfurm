# WBS 1A.6.4 — Re-ranking: top-10 → top-3 via cross-encoder (ms-marco-MiniLM)
# sentence-transformers is optional — gracefully degrades to score-based sort
from typing import List

from rag.retrieval import RetrievedChunk

_MODEL_NAME = "cross-encoder/ms-marco-MiniLM-L-6-v2"
_DEFAULT_TOP_N = 3

try:
    from sentence_transformers import CrossEncoder as _CrossEncoder
    _CROSS_ENCODER = _CrossEncoder(_MODEL_NAME)
    _RERANKER_AVAILABLE = True
except ImportError:
    _CROSS_ENCODER = None
    _RERANKER_AVAILABLE = False


def rerank(
    query: str,
    chunks: List[RetrievedChunk],
    top_n: int = _DEFAULT_TOP_N,
) -> List[RetrievedChunk]:
    """Re-rank chunks by cross-encoder relevance score.

    Falls back to similarity-based ordering if sentence-transformers is not
    installed (acceptable for development; install for production).

    Returns top_n most relevant chunks, highest score first.
    """
    if not chunks:
        return []

    top_n = min(top_n, len(chunks))

    if not _RERANKER_AVAILABLE or _CROSS_ENCODER is None:
        # Fallback: sort by vector similarity score descending
        return sorted(chunks, key=lambda c: c.similarity, reverse=True)[:top_n]

    pairs = [(query, chunk.content) for chunk in chunks]
    scores = _CROSS_ENCODER.predict(pairs)

    ranked = sorted(zip(scores, chunks), key=lambda x: x[0], reverse=True)
    return [chunk for _, chunk in ranked[:top_n]]
