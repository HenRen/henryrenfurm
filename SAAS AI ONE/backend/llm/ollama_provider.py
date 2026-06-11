# WBS 1A.9.3 — OllamaProvider: wraps OllamaClient in dezelfde interface
"""
OllamaProvider — implementatie van BaseLLMProvider voor lokale Ollama.

Werkt als plug-in vervanging voor OpenAIProvider.
Vereist dat OllamaClient draait op OLLAMA_BASE_URL (default: localhost:11434).
"""
import logging
from typing import AsyncGenerator, List

from ollama.client import OllamaClient
from llm.llm_provider import (
    BaseLLMProvider,
    CompletionMessage,
    EmbedResult,
    LLMProviderError,
)

logger = logging.getLogger(__name__)


class OllamaProvider(BaseLLMProvider):
    """
    LLM-provider die lokale Ollama gebruikt (llama3.2:8b + nomic-embed-text).

    Initialisatie:
        provider = OllamaProvider(ollama_client)
        # of met expliciete modellen:
        provider = OllamaProvider(ollama_client, llm_model="mistral:7b")
    """

    def __init__(
        self,
        client: OllamaClient,
        llm_model: str = "llama3.2:8b",
        embed_model: str = "nomic-embed-text",
    ) -> None:
        self._client = client
        self._llm_model = llm_model
        self._embed_model = embed_model

    @property
    def model_name(self) -> str:
        return self._llm_model

    @property
    def embed_model_name(self) -> str:
        return self._embed_model

    @property
    def provider_name(self) -> str:
        return "ollama"

    async def complete(
        self,
        messages: List[CompletionMessage],
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> str:
        try:
            return await self._client.chat(
                model=self._llm_model,
                messages=[{"role": m.role, "content": m.content} for m in messages],
                temperature=temperature,
            )
        except Exception as exc:
            raise LLMProviderError("ollama", str(exc)) from exc

    async def embed(self, text: str) -> EmbedResult:
        try:
            vector = await self._client.embed(model=self._embed_model, text=text)
            return EmbedResult(
                embedding=vector,
                model=self._embed_model,
            )
        except Exception as exc:
            raise LLMProviderError("ollama", str(exc)) from exc

    async def stream(
        self,
        messages: List[CompletionMessage],
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> AsyncGenerator[str, None]:
        async def _gen() -> AsyncGenerator[str, None]:
            try:
                async for chunk in self._client.generate_stream(
                    model=self._llm_model,
                    prompt=messages[-1].content if messages else "",
                    system=next(
                        (m.content for m in messages if m.role == "system"), None
                    ),
                ):
                    yield chunk
            except Exception as exc:
                logger.error("Ollama stream error: %s", exc)

        return _gen()

    async def health(self) -> bool:
        try:
            result = await self._client.health()
            return result.get("status") == "ok"
        except Exception:
            return False
