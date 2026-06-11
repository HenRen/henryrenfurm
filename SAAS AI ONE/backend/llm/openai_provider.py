# WBS 1A.9.2 — OpenAIProvider: wraps bestaande OpenAI-aanroepen
"""
OpenAIProvider — implementatie van BaseLLMProvider voor OpenAI GPT-4o.

Backward-compatible wrapper: alle bestaande code die direct `AsyncOpenAI`
aanroept blijft werken. Deze klasse is de gestandaardiseerde interface
die de provider-selector gebruikt.
"""
import logging
from typing import AsyncGenerator, List

from openai import AsyncOpenAI, OpenAIError

from llm.llm_provider import (
    BaseLLMProvider,
    CompletionMessage,
    EmbedResult,
    LLMProviderError,
)

logger = logging.getLogger(__name__)

_DEFAULT_LLM_MODEL = "gpt-4o"
_DEFAULT_EMBED_MODEL = "text-embedding-3-small"


class OpenAIProvider(BaseLLMProvider):
    """
    LLM-provider die OpenAI GPT-4o en text-embedding-3-small gebruikt.

    Initialisatie:
        provider = OpenAIProvider(api_key="sk-...")
        # of met expliciete modellen:
        provider = OpenAIProvider(api_key="sk-...", llm_model="gpt-4o-mini")
    """

    def __init__(
        self,
        api_key: str,
        llm_model: str = _DEFAULT_LLM_MODEL,
        embed_model: str = _DEFAULT_EMBED_MODEL,
    ) -> None:
        if not api_key:
            raise LLMProviderError("openai", "OpenAI API-key is niet geconfigureerd", retryable=False)
        self._client = AsyncOpenAI(api_key=api_key)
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
        return "openai"

    async def complete(
        self,
        messages: List[CompletionMessage],
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> str:
        try:
            response = await self._client.chat.completions.create(
                model=self._llm_model,
                messages=[{"role": m.role, "content": m.content} for m in messages],
                temperature=temperature,
                max_tokens=max_tokens,
            )
            return response.choices[0].message.content or ""
        except OpenAIError as exc:
            raise LLMProviderError("openai", str(exc)) from exc

    async def embed(self, text: str) -> EmbedResult:
        try:
            response = await self._client.embeddings.create(
                model=self._embed_model,
                input=text,
            )
            item = response.data[0]
            return EmbedResult(
                embedding=item.embedding,
                model=self._embed_model,
                token_count=response.usage.total_tokens if response.usage else None,
            )
        except OpenAIError as exc:
            raise LLMProviderError("openai", str(exc)) from exc

    async def stream(
        self,
        messages: List[CompletionMessage],
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> AsyncGenerator[str, None]:
        try:
            stream = await self._client.chat.completions.create(
                model=self._llm_model,
                messages=[{"role": m.role, "content": m.content} for m in messages],
                stream=True,
                temperature=temperature,
                max_tokens=max_tokens,
            )
        except OpenAIError as exc:
            raise LLMProviderError("openai", str(exc)) from exc

        async def _gen() -> AsyncGenerator[str, None]:
            try:
                async for chunk in stream:
                    delta = chunk.choices[0].delta if chunk.choices else None
                    if delta and delta.content:
                        yield delta.content
            except OpenAIError as exc:
                logger.error("OpenAI stream error: %s", exc)

        return _gen()

    async def health(self) -> bool:
        try:
            # Lightweight call — list models, no generation cost
            await self._client.models.list()
            return True
        except Exception:
            return False
