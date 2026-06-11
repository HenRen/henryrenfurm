# WBS 1A.12.1 — Ollama resource-monitor: CPU/RAM/VRAM per minuut → Supabase
"""
OllamaMetricsCollector — verzamelt elke 60 seconden:
  - CPU%, RAM gebruik (total/used/%), VRAM (als beschikbaar via nvidia-smi)
  - Ollama status (bereikbaar/onbereikbaar)
  - Actieve modellen

Schrijft naar Supabase `ollama_metrics` tabel.
Draait als daemon: asyncio.run(collector.run_forever())

Start via: python -m monitoring.ollama_metrics
"""
import asyncio
import logging
import os
from datetime import datetime, timezone
from typing import Optional, Dict, Any

import psutil

logger = logging.getLogger(__name__)

_COLLECT_INTERVAL_SECONDS = 60


def _get_vram_mb() -> Optional[float]:
    """
    Leest VRAM-gebruik via nvidia-smi.
    Geeft None terug als geen NVIDIA GPU beschikbaar is.
    """
    try:
        import subprocess
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.used,memory.total",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=5,
        )
        if result.returncode == 0:
            lines = result.stdout.strip().splitlines()
            if lines:
                used_mb, total_mb = (float(v) for v in lines[0].split(","))
                return used_mb
    except Exception:
        pass
    return None


def _collect_host_metrics() -> Dict[str, Any]:
    """Verzamelt host-niveau statistieken via psutil."""
    ram = psutil.virtual_memory()
    return {
        "cpu_percent": psutil.cpu_percent(interval=1),
        "ram_total_gb": round(ram.total / (1024 ** 3), 2),
        "ram_used_gb": round(ram.used / (1024 ** 3), 2),
        "ram_percent": ram.percent,
        "vram_used_mb": _get_vram_mb(),
    }


class OllamaMetricsCollector:
    """
    Periodieke collector voor Ollama resource-metrics.

    Gebruik:
        collector = OllamaMetricsCollector(supabase_client, ollama_client)
        await collector.collect_once()          # één meting
        await collector.run_forever()           # elke 60s continu
    """

    def __init__(self, supabase, ollama_client, interval: int = _COLLECT_INTERVAL_SECONDS):
        self._supabase = supabase
        self._ollama = ollama_client
        self._interval = interval

    async def collect_once(self) -> Dict[str, Any]:
        """
        Voert één meting uit en schrijft naar Supabase.
        Geeft de gemeten waarden terug.
        """
        now = datetime.now(timezone.utc).isoformat()
        host = _collect_host_metrics()

        # Ollama status
        ollama_ok = False
        active_models: list = []
        try:
            health = await self._ollama.health()
            ollama_ok = health.get("status") == "ok"
            models_resp = health.get("models", {})
            active_models = [m["name"] for m in models_resp.get("models", [])]
        except Exception:
            ollama_ok = False

        record = {
            "collected_at": now,
            "ollama_ok": ollama_ok,
            "active_models": active_models,
            **host,
        }

        try:
            self._supabase.table("ollama_metrics").insert(record).execute()
        except Exception as exc:
            logger.warning("Metrics schrijven naar Supabase mislukt: %s", exc)

        return record

    async def run_forever(self) -> None:
        """Verzamelt metrics elke `interval` seconden tot het proces stopt."""
        logger.info("OllamaMetricsCollector gestart (interval: %ds)", self._interval)
        while True:
            try:
                record = await self.collect_once()
                logger.debug(
                    "Metrics: CPU=%.1f%% RAM=%.1fGB Ollama=%s",
                    record["cpu_percent"], record["ram_used_gb"],
                    "OK" if record["ollama_ok"] else "DOWN",
                )
            except Exception as exc:
                logger.error("Metrics collectie fout: %s", exc)

            await asyncio.sleep(self._interval)


if __name__ == "__main__":
    """Daemon entry-point: python -m monitoring.ollama_metrics"""
    import sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

    logging.basicConfig(level=logging.INFO)

    from core.config import get_settings
    from core.database import get_supabase_admin
    from ollama.client import OllamaClient

    settings = get_settings()
    supabase = get_supabase_admin()
    ollama = OllamaClient(base_url=settings.ollama_base_url)

    collector = OllamaMetricsCollector(supabase, ollama)
    asyncio.run(collector.run_forever())
