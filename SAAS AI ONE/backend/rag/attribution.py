# WBS 1A.10.3 — Bron-attributie: 'Kennisbank' vs 'Exact/AFAS/SQL'
"""
format_sources_for_prompt() — formatteert multi-source chunks als context
voor het LLM, met duidelijke bron-labels per chunk.

build_source_list() — maakt de gesorteerde bronlijst voor het API-antwoord,
met systeem-naam + record-ID per unieke bron.
"""
from typing import List

from rag.multi_source import MultiSourceChunk

# Leesbare labels per bronsysteem
_SOURCE_LABEL_MAP = {
    "exact_online": "Exact Online",
    "afas": "AFAS",
    "m365": "Microsoft 365",
    "sql": "SQL-database",
    "api": "Externe API",
    "kennisbank": "Kennisbank",
}


def _system_label(bron_systeem: str) -> str:
    return _SOURCE_LABEL_MAP.get(bron_systeem, bron_systeem)


def format_sources_for_prompt(chunks: List[MultiSourceChunk]) -> str:
    """
    Formatteert chunks als genummerde context-blokken voor het LLM.
    Elk blok toont de bronnaam, titel en record-ID zodat het model
    correct kan attribueren.

    Voorbeeld output:
        [Bron 1] Kennisbank | Handleiding onboarding (ID: doc-123)
        <content>

        ---

        [Bron 2] Exact Online | Verkoopfactuur 2026-001 (ID: eo-456)
        <content>
    """
    parts = []
    for i, chunk in enumerate(chunks, 1):
        label = _system_label(chunk.bron_systeem)
        parts.append(
            f"[Bron {i}] {label} | {chunk.title} (ID: {chunk.record_id})\n"
            f"{chunk.content}"
        )
    return "\n\n---\n\n".join(parts)


def build_source_list(chunks: List[MultiSourceChunk]) -> List[dict]:
    """
    Maakt een gesorteerde lijst van unieke bronnen voor het API-antwoord.
    Volgorde: klant-systemen eerst (meest specifiek), daarna kennisbank.

    Retourneert:
        [
          {
            "system": "Exact Online",
            "bron_systeem": "exact_online",
            "bron_type": "klant_systeem",
            "record_id": "eo-456",
            "title": "Verkoopfactuur 2026-001"
          },
          ...
        ]
    """
    seen: set = set()
    klant_sources: List[dict] = []
    kb_sources: List[dict] = []

    for chunk in chunks:
        key = (chunk.bron_systeem, chunk.record_id)
        if key in seen:
            continue
        seen.add(key)

        entry = {
            "system": _system_label(chunk.bron_systeem),
            "bron_systeem": chunk.bron_systeem,
            "bron_type": chunk.bron_type,
            "record_id": chunk.record_id,
            "title": chunk.title,
        }

        if chunk.bron_type == "klant_systeem":
            klant_sources.append(entry)
        else:
            kb_sources.append(entry)

    return klant_sources + kb_sources
