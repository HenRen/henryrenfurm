# WBS 1A.2.4 — model_manager.py: pull, list, delete Ollama models
import asyncio
from typing import List, Optional

from ollama.client import OllamaClient, OllamaError

# Models used by the platform — ordered by priority
REQUIRED_MODELS = [
    "llama3.2:8b",       # primary LLM (WBS 1A.2.1)
    "nomic-embed-text",  # embedding model (WBS 1A.2.2)
    "mistral:7b",        # heavy-task backup (WBS 1A.2.3)
]

EMBED_MODEL = "nomic-embed-text"
PRIMARY_MODEL = "llama3.2:8b"
BACKUP_MODEL = "mistral:7b"
CUSTOM_MODEL = "klant-assistent"


async def list_models(base_url: str = "http://localhost:11434") -> List[str]:
    """Return names of all locally available models."""
    client = OllamaClient(base_url=base_url)
    models = await client.list_models()
    return [m["name"] for m in models]


async def pull_model(
    model: str,
    base_url: str = "http://localhost:11434",
) -> None:
    """Download a model. Blocks until the download is complete."""
    print(f"[model_manager] Downloading {model}...")
    client = OllamaClient(base_url=base_url)
    await client.pull_model(model)
    print(f"[model_manager] {model} ready.")


async def delete_model(
    model: str,
    base_url: str = "http://localhost:11434",
) -> None:
    """Remove a locally stored model to free disk space."""
    client = OllamaClient(base_url=base_url)
    await client.delete_model(model)
    print(f"[model_manager] {model} removed.")


async def ensure_required_models(
    base_url: str = "http://localhost:11434",
    skip: Optional[List[str]] = None,
) -> None:
    """Pull any required models that are not yet available.

    Used during initial server setup and after Ollama upgrades.
    Pass skip=[...] to exclude specific models (e.g. during tests).
    """
    skip = skip or []
    available = set(await list_models(base_url))
    for model in REQUIRED_MODELS:
        if model in skip:
            continue
        # Ollama model names may include a digest suffix after pulling
        already = any(m.startswith(model.split(":")[0]) for m in available)
        if not already:
            await pull_model(model, base_url)
        else:
            print(f"[model_manager] {model} already available — skipping.")


async def model_status(base_url: str = "http://localhost:11434") -> dict:
    """Return presence status for all required models."""
    available = set(await list_models(base_url))
    return {
        model: any(m.startswith(model.split(":")[0]) for m in available)
        for model in REQUIRED_MODELS + [CUSTOM_MODEL]
    }


# ── CLI entry point ───────────────────────────────────────────────
# Usage: python -m ollama.model_manager [pull|list|delete|status] [model]

if __name__ == "__main__":
    import sys

    async def main() -> None:
        cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
        model = sys.argv[2] if len(sys.argv) > 2 else ""

        if cmd == "list":
            models = await list_models()
            print("\n".join(models) if models else "No models installed.")
        elif cmd == "pull":
            if not model:
                print("Usage: model_manager.py pull <model>")
                sys.exit(1)
            await pull_model(model)
        elif cmd == "delete":
            if not model:
                print("Usage: model_manager.py delete <model>")
                sys.exit(1)
            await delete_model(model)
        elif cmd == "ensure":
            await ensure_required_models()
        elif cmd == "status":
            status = await model_status()
            for name, present in status.items():
                icon = "✓" if present else "✗"
                print(f"  {icon} {name}")
        else:
            print(f"Unknown command: {cmd}. Use pull|list|delete|ensure|status")
            sys.exit(1)

    asyncio.run(main())
