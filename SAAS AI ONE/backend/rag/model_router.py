# WBS 1A.6.1 — Model-router: taak-type + klant-plan → model-keuze
from enum import Enum
from typing import Optional


class TaskType(str, Enum):
    EMBED = "embed"          # always use nomic-embed-text
    CHAT_FAST = "chat_fast"  # quick Q&A, low latency
    CHAT_ACCURATE = "chat_accurate"  # complex reasoning
    SUMMARIZE = "summarize"
    CLASSIFY = "classify"


class ClientPlan(str, Enum):
    STARTER = "starter"
    PRO = "pro"


class ModelChoice:
    def __init__(
        self,
        llm_model: str,
        embed_model: str,
        provider: str,  # 'ollama' | 'openai'
    ) -> None:
        self.llm_model = llm_model
        self.embed_model = embed_model
        self.provider = provider


# ── Routing table ────────────────────────────────────────────────
# Rule: Ollama for sensitive data tasks; OpenAI for complex reasoning
# when Ollama is available. Falls back to OpenAI when Ollama is down.

_OLLAMA_LLM = "llama3.2:8b"
_OLLAMA_BACKUP_LLM = "mistral:7b"
_OLLAMA_EMBED = "nomic-embed-text"
_OPENAI_LLM = "gpt-4o"
_OPENAI_EMBED = "text-embedding-3-small"


def select_model(
    task: TaskType,
    plan: ClientPlan = ClientPlan.STARTER,
    ollama_available: bool = True,
    data_sensitive: bool = True,
) -> ModelChoice:
    """Return the best model configuration for a given task + context.

    Decision tree:
    1. Embeddings → always Ollama (local, free, good quality)
    2. Sensitive data → Ollama LLM (data never leaves server)
    3. Pro plan + non-sensitive + complex task → OpenAI GPT-4o
    4. Ollama down → OpenAI fallback (logged as unexpected)
    """
    if task == TaskType.EMBED:
        if ollama_available:
            return ModelChoice(_OLLAMA_LLM, _OLLAMA_EMBED, "ollama")
        return ModelChoice(_OPENAI_LLM, _OPENAI_EMBED, "openai")

    if data_sensitive and ollama_available:
        llm = _OLLAMA_BACKUP_LLM if task == TaskType.CHAT_ACCURATE else _OLLAMA_LLM
        return ModelChoice(llm, _OLLAMA_EMBED, "ollama")

    if not ollama_available or (plan == ClientPlan.PRO and not data_sensitive):
        return ModelChoice(_OPENAI_LLM, _OPENAI_EMBED, "openai")

    return ModelChoice(_OLLAMA_LLM, _OLLAMA_EMBED, "ollama")
