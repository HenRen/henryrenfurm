# WBS 1A.7.5 — Rate-limiter voor extractors
# Exact Online heeft een limiet van 5000 req/dag per koppeling.
# We tellen API-aanroepen per (tenant_id, source_system, dag) in Supabase.
import json
from datetime import date, timezone
from typing import Optional

from supabase import Client


# Limieten per bronsysteem (requests per dag)
_DAILY_LIMITS = {
    "exact_online": 4500,  # Exact limit is 5000 — buffer van 500
    "afas": 10_000,
    "m365": 10_000,
    "sql": 100_000,        # SQL: geen API-limiet, maar voorkom runaway queries
    "api": 1_000,          # Conservatief voor generieke API's
}

_DEFAULT_LIMIT = 5_000


class RateLimitExceeded(Exception):
    """Raised when a tenant has exceeded their daily API quota for a source."""


class RateLimiter:
    """Tracks API usage per (tenant, source_system, dag) in Supabase.

    Designed for cooperative rate-limiting — extractors call check_and_increment()
    before each API request. If the limit is reached, extraction stops gracefully
    and the next sync will continue where it left off (delta sync).
    """

    def __init__(self, supabase: Client) -> None:
        self._db = supabase

    def _today(self) -> str:
        return date.today().isoformat()

    def _limit_for(self, source_system: str) -> int:
        return _DAILY_LIMITS.get(source_system, _DEFAULT_LIMIT)

    def get_usage(self, tenant_id: str, source_system: str) -> int:
        """Return today's request count for this tenant + source."""
        today = self._today()
        result = (
            self._db.table("klant_api_usage")
            .select("request_count")
            .eq("tenant_id", tenant_id)
            .eq("source_system", source_system)
            .eq("dag", today)
            .execute()
        )
        rows = result.data or []
        return rows[0]["request_count"] if rows else 0

    def check_and_increment(
        self,
        tenant_id: str,
        source_system: str,
        increment: int = 1,
    ) -> int:
        """Check limit and increment counter. Returns new count.

        Raises RateLimitExceeded if the limit would be exceeded.
        Uses Supabase upsert for atomicity (best-effort, not strict).
        """
        limit = self._limit_for(source_system)
        current = self.get_usage(tenant_id, source_system)

        if current + increment > limit:
            raise RateLimitExceeded(
                f"{source_system}: dagelijks API-limiet bereikt "
                f"({current}/{limit} req). Sync hervat morgen automatisch."
            )

        today = self._today()
        self._db.table("klant_api_usage").upsert(
            {
                "tenant_id": tenant_id,
                "source_system": source_system,
                "dag": today,
                "request_count": current + increment,
            },
            on_conflict="tenant_id,source_system,dag",
        ).execute()

        return current + increment

    def remaining(self, tenant_id: str, source_system: str) -> int:
        """Return remaining requests for today."""
        limit = self._limit_for(source_system)
        used = self.get_usage(tenant_id, source_system)
        return max(0, limit - used)
