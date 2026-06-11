# WBS 1A.9.1 — BaseLLMProvider abstracte klasse
"""
LLMProvider interface voor OpenAI ↔ Ollama switch.

Alle concrete providers implementeren deze ABC.
Gebruik `select_provider()` uit provider_selector.py om de juiste
provider te kiezen op basis van klant-plan, data-gevoeligheid en
Ollama-beschikbaarheid.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import AsyncGenerator, List, Optional


@dataclass
class CompletionMessage:
    """Eén bericht in een chat-completion aanroep."""
    role: str   # 'system' | 'user' | 'assistant'
    content: str


@dataclass
class EmbedResult:
    """Resultaat van een embed()-aanroep."""
    embedding: List[float]
    model: str
    token_count: Optional[int] = None


class BaseLLMProvider(ABC):
    """
    Abstracte basisklasse voor alle LLM-providers.

    Implementeer:
      - complete()  — non-streaming chat completion
      - embed()     — tekst → vector
      - stream()    — streaming chat completion (SSE)
      - health()    — is de provider bereikbaar?
      - model_name  — naam van het actieve model (property)
    """

    @property
    @abstractmethod
    def model_name(self) -> str:
        """Naam van het actieve LLM-model, bijv. 'gpt-4o' of 'llama3.2:8b'."""

    @property
    @abstractmethod
    def embed_model_name(self) -> str:
        """Naam van het actieve embedding-model."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Mensleesbare naam: 'openai' of 'ollama'."""

    @abstractmethod
    async def complete(
        self,
        messages: List[CompletionMessage],
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> str:
        """
        Non-streaming chat completion.
        Gooit een LLMProviderError bij tijdelijke fouten.
        """

    @abstractmethod
    async def embed(self, text: str) -> EmbedResult:
        """
        Zet tekst om naar een embedding-vector.
        Gooit een LLMProviderError bij fouten.
        """

    @abstractmethod
    async def stream(
        self,
        messages: List[CompletionMessage],
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> AsyncGenerator[str, None]:
        """
        Streaming chat completion — yieldt tekst-chunks.
        Gooit een LLMProviderError bij fouten die vóór streaming optreden.
        Fouten ná het starten van de stream worden gelogd en de stream wordt gestopt.
        """

    @abstractmethod
    async def health(self) -> bool:
        """
        Controleert of de provider bereikbaar en operationeel is.
        Geeft True als gezond, False als onbereikbaar/defect.
        Gooit NOOIT een exception — altijd een bool teruggeven.
        """


class LLMProviderError(Exception):
    """Raised wanneer een LLM-provider aanroep mislukt."""
    def __init__(self, provider: str, message: str, retryable: bool = True) -> None:
        self.provider = provider
        self.retryable = retryable
        super().__init__(f"[{provider}] {message}")
