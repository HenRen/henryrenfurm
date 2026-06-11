"""
Root-level conftest.py — sets required env vars before any test module is imported.

These are placeholder values used only for test collection and unit tests.
Integration tests against real Supabase/Stripe should use a .env.test file.
"""
import os

# Set before any module-level `from main import app` triggers Settings()
_TEST_ENV = {
    "SUPABASE_URL": "https://placeholder.supabase.co",
    "SUPABASE_SERVICE_ROLE_KEY": "placeholder-service-role-key",
    "JWT_SECRET": "placeholder-jwt-secret",
}

for key, value in _TEST_ENV.items():
    os.environ.setdefault(key, value)
