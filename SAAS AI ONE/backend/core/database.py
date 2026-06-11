from functools import lru_cache

from supabase import Client, create_client

from core.config import get_settings


@lru_cache
def get_supabase() -> Client:
    """
    Cached Supabase client using the service role key.
    The service role key bypasses RLS — use only in backend code
    where tenant isolation is enforced manually via tenant_id filters.
    Never expose this key to the frontend.
    """
    settings = get_settings()
    return create_client(settings.supabase_url, settings.supabase_service_role_key)
