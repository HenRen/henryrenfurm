"""LLM provider abstraction layer — WBS 1A.9"""
from llm.llm_provider import BaseLLMProvider, CompletionMessage, EmbedResult, LLMProviderError
from llm.openai_provider import OpenAIProvider
from llm.ollama_provider import OllamaProvider
from llm.provider_selector import select_provider, ProviderChoice

__all__ = [
    "BaseLLMProvider",
    "CompletionMessage",
    "EmbedResult",
    "LLMProviderError",
    "OpenAIProvider",
    "OllamaProvider",
    "select_provider",
    "ProviderChoice",
]
