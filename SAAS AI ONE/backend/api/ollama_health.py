# WBS 1A.3.4 — GET /api/v1/ollama/health
from typing import Annotated

from fastapi import APIRouter, Depends
import psutil

from core.config import Settings, get_settings
from ollama.client import OllamaClient
from ollama.model_manager import model_status

router = APIRouter()


@router.get("/ollama/health")
async def ollama_health(
    settings: Annotated[Settings, Depends(get_settings)],
) -> dict:
    """Public-ish health check for the Ollama service.

    Returns model presence, Ollama version, and host resource usage.
    Used by the admin dashboard (1A.12.3) and provider-selector (1A.9.4).
    """
    client = OllamaClient(base_url=settings.ollama_base_url)
    ollama_info = await client.health()

    # Host resource usage (psutil) — meaningful on the Ollama server itself
    cpu_percent = psutil.cpu_percent(interval=None)
    mem = psutil.virtual_memory()

    models: dict = {}
    try:
        models = await model_status(settings.ollama_base_url)
    except Exception:
        pass

    return {
        "ollama": ollama_info,
        "models": models,
        "host": {
            "cpu_percent": cpu_percent,
            "ram_total_gb": round(mem.total / 1024**3, 1),
            "ram_used_gb": round(mem.used / 1024**3, 1),
            "ram_percent": mem.percent,
        },
    }
