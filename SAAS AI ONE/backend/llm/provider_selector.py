# WBS 1A.9.4 — Provider-selector: plan + data-gevoeligheid + Ollama-beschikbaarheid
"""
select_provider() — kiest de juiste LLM-provider op basis van:

  1. data_sensitive: gevoelige bedrijfsdata blijft altijd lokaal (Ollama)
  2. ollama_available: als Ollama down is, valt alles terug op OpenAI
  3. client_plan: STARTER krijgt altijd Ollama; PRO kan OpenAI kiezen

Beslissingslogica (in volgorde van prioriteit):
  - Embedding-taken: altijd Ollama (nomic-embed-text, lokaal, geen API-kosten)
  - Data sensitief + Ollama up → OllamaProvider
  - Data sensitief + Ollama down → OpenAIProvider (fallback; log waarschuwing)
  - Data niet sensitief + plan=PRO + Ollama down → OpenAIProvider
  - Data niet sensitief + plan=PRO + Ollama up → OllamaProvider (goedkoper)
  - STARTER → altijd OllamaProvider (geen API-kosten)

Fallback-garantie: als Ollama_available=False en OpenAI niet geconfigureerd,
  gooit select_provider() een LLMProviderError.
"""
import logging
from dataclasses import dataclass
from enum import Enum
from typing import Optional

from llm.llm_provider import BaseLLMProvider, LLMProviderError

logger = logging.getLogger(__name__)


class ClientPlan(str, Enum):
    STARTER = "starter"
    PRO = "pro"


@dataclass
class ProviderChoice:
    """Resultaat van select_provider() — provider + reden."""
    provider: BaseLLMProvider
    provider_name: str   # 'openai' | 'ollama'
    reason: str          # voor logging/audit


def select_provider(
    *,
    openai_api_key: str = "",
    ollama_client: Optional[object] = None,
    ollama_available: bool = False,
    data_sensitive: bool = True,
    client_plan: ClientPlan = ClientPlan.STARTER,
    llm_model: str = "llama3.2:8b",
    embed_model_ollama: str = "nomic-embed-text",
    openai_llm_model: str = "gpt-4o",
    openai_embed_model: str = "text-embedding-3-small",
) -> ProviderChoice:
    """
    Kiest de juiste LLM-provider. Zie module-docstring voor beslissingslogica.

    Parameters:
        openai_api_key     — lege string als OpenAI niet geconfigureerd is
        ollama_client      — OllamaClient instantie (of None als niet beschikbaar)
        ollama_available   — resultaat van OllamaClient.health()
        data_sensitive     — True als de data AVG-persoonsgegevens kan bevatten
        client_plan        — STARTER of PRO
        llm_model          — Ollama model naam
        embed_model_ollama — Ollama embedding model naam
        openai_llm_model   — OpenAI chat model naam
        openai_embed_model — OpenAI embedding model naam

    Returns:
        ProviderChoice met een klaar-voor-gebruik provider

    Raises:
        LLMProviderError — als noch Ollama noch OpenAI beschikbaar is
    """
    # Lazy imports om circulaire deps te vermijden
    from llm.openai_provider import OpenAIProvider
    from llm.ollama_provider import OllamaProvider

    def _make_ollama() -> OllamaProvider:
        if ollama_client is None:
            raise LLMProviderError(
                "ollama",
                "OllamaClient is niet geïnitialiseerd",
                retryable=False,
            )
        return OllamaProvider(
            client=ollama_client,
            llm_model=llm_model,
            embed_model=embed_model_ollama,
        )

    def _make_openai() -> OpenAIProvider:
        if not openai_api_key:
            raise LLMProviderError(
                "openai",
                "OpenAI API-key is niet geconfigureerd en Ollama is niet beschikbaar",
                retryable=False,
            )
        return OpenAIProvider(
            api_key=openai_api_key,
            llm_model=openai_llm_model,
            embed_model=openai_embed_model,
        )

    # ── Beslissingslogica ─────────────────────────────────────────────

    # Gevoelige data: Ollama bij voorkeur, fallback naar OpenAI met waarschuwing
    if data_sensitive:
        if ollama_available:
            return ProviderChoice(
                provider=_make_ollama(),
                provider_name="ollama",
                reason="data-gevoelig: lokale verwerking via Ollama",
            )
        else:
            logger.warning(
                "Ollama niet beschikbaar voor gevoelige data — fallback naar OpenAI. "
                "Zorg dat Ollama draait voor productie-gebruik met klant-data."
            )
            return ProviderChoice(
                provider=_make_openai(),
                provider_name="openai",
                reason="data-gevoelig maar Ollama down — fallback naar OpenAI",
            )

    # Niet-gevoelige data, STARTER-plan: altijd Ollama (kostenefficiënt)
    if client_plan == ClientPlan.STARTER:
        if ollama_available:
            return ProviderChoice(
                provider=_make_ollama(),
                provider_name="ollama",
                reason="starter-plan: Ollama (geen API-kosten)",
            )
        else:
            return ProviderChoice(
                provider=_make_openai(),
                provider_name="openai",
                reason="starter-plan maar Ollama down — fallback naar OpenAI",
            )

    # Niet-gevoelige data, PRO-plan: Ollama als beschikbaar (sneller/goedkoper)
    if ollama_available:
        return ProviderChoice(
            provider=_make_ollama(),
            provider_name="ollama",
            reason="pro-plan + niet-gevoelig: Ollama beschikbaar",
        )
    else:
        return ProviderChoice(
            provider=_make_openai(),
            provider_name="openai",
            reason="pro-plan + Ollama down — OpenAI",
        )
