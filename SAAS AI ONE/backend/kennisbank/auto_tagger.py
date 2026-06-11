# WBS 2.1.4 — Auto-tagging bij ingestion: LLM → 3–5 tags
"""
generate_tags() — roept de LLM-provider aan met een tagging-prompt
en geeft 3–5 Nederlandse tags terug.

Werkt met zowel OpenAI (GPT-4o-mini) als Ollama (llama3.2:8b).
Graceful fallback: als LLM niet beschikbaar, geeft lege lijst terug.

Gebruik:
    tags = await generate_tags(
        title="Factuurverwerking in Exact Online",
        body_plain="...",
        provider=llm_provider,
    )
    # → ["exact online", "facturen", "boekhouding", "automatisering"]
"""
from __future__ import annotations

import json
import logging
import re
from typing import List

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = (
    "Jij bent een kennisbankbeheerder. "
    "Genereer 3 tot 5 relevante, korte tags in het Nederlands voor het gegeven artikel. "
    "Tags zijn altijd lowercase, maximaal 3 woorden per tag. "
    "Antwoord uitsluitend met een JSON-array: [\"tag1\", \"tag2\", ...]"
)

_MAX_BODY_CHARS = 1200  # beperkt de context om tokens te sparen


async def generate_tags(
    title: str,
    body_plain: str,
    provider,  # BaseLLMProvider — maar niet direct geïmporteerd om circulaire deps te vermijden
    max_tags: int = 5,
) -> List[str]:
    """
    Genereert 3–5 tags voor een kennisbankartikel via de LLM-provider.

    Parameters
    ----------
    title       : artikeltitel
    body_plain  : gestripte tekstinhoud
    provider    : BaseLLMProvider instantie
    max_tags    : maximum aantal tags (default 5)

    Geeft lege lijst terug bij fout of onverwachte LLM-output.
    """
    snippet = body_plain[:_MAX_BODY_CHARS]
    user_msg = f"Titel: {title}\n\nInhoud:\n{snippet}"

    try:
        from llm.llm_provider import CompletionMessage
        messages = [
            CompletionMessage(role="system", content=_SYSTEM_PROMPT),
            CompletionMessage(role="user", content=user_msg),
        ]
        raw = await provider.complete(messages, temperature=0.2, max_tokens=100)
        return _parse_tags(raw, max_tags)
    except Exception as exc:
        logger.warning("Auto-tagging mislukt (niet kritiek): %s", exc)
        return []


def _parse_tags(raw: str, max_tags: int) -> List[str]:
    """
    Parseet JSON-array uit de LLM-response.
    Accepteert ook code-blocks: ```json [...] ```.
    """
    # Verwijder markdown code-block als aanwezig
    cleaned = re.sub(r"```(?:json)?\s*", "", raw).strip().rstrip("`").strip()

    # Zoek eerste JSON-array in de tekst
    match = re.search(r"\[.*?\]", cleaned, re.DOTALL)
    if not match:
        logger.debug("Geen JSON-array gevonden in tag-response: %r", raw[:200])
        return []

    try:
        tags = json.loads(match.group(0))
    except json.JSONDecodeError:
        logger.debug("JSON parse fout in tag-response: %r", match.group(0))
        return []

    # Valideer en saniteer
    result = []
    for tag in tags:
        if not isinstance(tag, str):
            continue
        cleaned_tag = tag.strip().lower()[:50]  # max 50 chars, lowercase
        if cleaned_tag and cleaned_tag not in result:
            result.append(cleaned_tag)
        if len(result) >= max_tags:
            break

    return result
