# Tests voor WBS 1A Fase C — encryption, rate_limiter, sync engine, API endpoints
import base64
import json
import os
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from core.encryption import encrypt_credentials, decrypt_credentials, EncryptionError
from sync.rate_limiter import RateLimiter, RateLimitExceeded


# ── AES-256-GCM Encryption (1A.8.2) ──────────────────────────────

@pytest.fixture(autouse=True)
def set_encryption_key(monkeypatch):
    """Provide a valid 32-byte base64 key for all encryption tests."""
    key = base64.b64encode(b"A" * 32).decode()
    monkeypatch.setenv("CREDENTIALS_ENCRYPTION_KEY", key)


def test_encrypt_returns_bytes():
    creds = {"client_id": "abc", "client_secret": "secret"}
    encrypted = encrypt_credentials(creds)
    assert isinstance(encrypted, bytes)
    assert len(encrypted) > 30


def test_decrypt_round_trip():
    creds = {"client_id": "abc", "refresh_token": "tok123", "division": "99999"}
    encrypted = encrypt_credentials(creds)
    decrypted = decrypt_credentials(encrypted)
    assert decrypted == creds


def test_two_encryptions_differ():
    """Each encryption uses a random nonce — ciphertexts must differ."""
    creds = {"key": "value"}
    enc1 = encrypt_credentials(creds)
    enc2 = encrypt_credentials(creds)
    assert enc1 != enc2


def test_tampered_ciphertext_raises():
    creds = {"key": "value"}
    encrypted = encrypt_credentials(creds)
    # Flip one byte in the ciphertext portion
    raw = bytearray(base64.b64decode(encrypted))
    raw[20] ^= 0xFF
    tampered = base64.b64encode(bytes(raw))
    with pytest.raises(EncryptionError):
        decrypt_credentials(tampered)


def test_missing_key_raises(monkeypatch):
    monkeypatch.delenv("CREDENTIALS_ENCRYPTION_KEY", raising=False)
    with pytest.raises(EncryptionError, match="not set"):
        encrypt_credentials({"a": "b"})


def test_wrong_key_length_raises(monkeypatch):
    # 16-byte key (AES-128) is rejected — we require AES-256 (32 bytes)
    short_key = base64.b64encode(b"B" * 16).decode()
    monkeypatch.setenv("CREDENTIALS_ENCRYPTION_KEY", short_key)
    with pytest.raises(EncryptionError, match="32 bytes"):
        encrypt_credentials({"a": "b"})


# ── Rate limiter (1A.7.5) ─────────────────────────────────────────

def _mock_supabase_usage(count: int) -> MagicMock:
    """Return a mock Supabase client that reports `count` API calls today."""
    mock = MagicMock()
    chain = mock.table.return_value
    # For get_usage (SELECT)
    chain.select.return_value.eq.return_value.eq.return_value.eq.return_value.execute.return_value = MagicMock(
        data=[{"request_count": count}] if count > 0 else []
    )
    # For check_and_increment (UPSERT)
    chain.upsert.return_value.execute.return_value = MagicMock(data=[])
    return mock


def test_rate_limiter_allows_under_limit():
    mock_db = _mock_supabase_usage(100)
    rl = RateLimiter(mock_db)
    # Should not raise — Exact Online limit is 4500, used 100
    new_count = rl.check_and_increment("tenant-1", "exact_online")
    assert new_count == 101


def test_rate_limiter_blocks_over_limit():
    mock_db = _mock_supabase_usage(4500)
    rl = RateLimiter(mock_db)
    with pytest.raises(RateLimitExceeded, match="limiet bereikt"):
        rl.check_and_increment("tenant-1", "exact_online")


def test_rate_limiter_remaining():
    mock_db = _mock_supabase_usage(1000)
    rl = RateLimiter(mock_db)
    remaining = rl.remaining("tenant-1", "exact_online")
    assert remaining == 3500  # 4500 - 1000


# ── Sync engine (1A.7.1–1A.7.4) ──────────────────────────────────

@pytest.mark.asyncio
async def test_run_full_sync_no_configs():
    """Full sync with no configured systems returns empty list."""
    from sync.engine import run_full_sync

    mock_db = MagicMock()
    mock_db.table.return_value.select.return_value.eq.return_value.eq.return_value.execute.return_value = MagicMock(data=[])
    mock_ollama = MagicMock()

    results = await run_full_sync("tenant-1", mock_db, mock_ollama)
    assert results == []


@pytest.mark.asyncio
async def test_run_delta_sync_missing_config_returns_failed():
    """Delta sync with no config returns a SyncResult with status=mislukt."""
    from sync.engine import run_delta_sync

    mock_db = MagicMock()
    mock_db.table.return_value.select.return_value.eq.return_value.eq.return_value.execute.return_value = MagicMock(data=[])
    mock_ollama = MagicMock()

    result = await run_delta_sync(
        tenant_id="tenant-1",
        source_system="exact_online",
        since=datetime.now(timezone.utc),
        supabase=mock_db,
        ollama=mock_ollama,
    )
    assert result.status == "mislukt"


# ── API endpoints (1A.8.1–1A.8.5) ────────────────────────────────

@pytest.fixture
def api_client():
    from main import app
    from fastapi.testclient import TestClient
    return TestClient(app)


def _auth_headers():
    return {"Authorization": "Bearer test-token"}


def test_list_systemen_requires_auth(api_client):
    resp = api_client.get("/api/v1/systemen")
    assert resp.status_code == 401


def test_sync_runs_requires_auth(api_client):
    resp = api_client.get("/api/v1/sync/runs")
    assert resp.status_code == 401


def test_webhook_accepts_unauthenticated_post(api_client):
    """Webhook endpoint does not require user JWT — it's called by n8n."""
    from sync.engine import SyncResult
    from main import app
    from core.database import get_supabase

    mock_db = MagicMock()
    app.dependency_overrides[get_supabase] = lambda: mock_db

    try:
        with patch("api.sync_api.run_delta_sync", new_callable=AsyncMock) as mock_sync:
            mock_sync.return_value = SyncResult(
                tenant_id="t", source_system="exact_online",
                records_verwerkt=5, status="voltooid"
            )
            resp = api_client.post(
                "/api/v1/sync/webhook",
                json={
                    "tenant_id": "tenant-1",
                    "source_system": "exact_online",
                    "since": "2026-06-01T00:00:00Z",
                },
            )
    finally:
        app.dependency_overrides.pop(get_supabase, None)

    assert resp.status_code == 200
    assert resp.json()["status"] == "voltooid"


def test_webhook_invalid_since_returns_422(api_client):
    from main import app
    from core.database import get_supabase

    mock_db = MagicMock()
    app.dependency_overrides[get_supabase] = lambda: mock_db

    try:
        resp = api_client.post(
            "/api/v1/sync/webhook",
            json={
                "tenant_id": "t",
                "source_system": "exact_online",
                "since": "GEEN-DATUM",
            },
        )
    finally:
        app.dependency_overrides.pop(get_supabase, None)

    assert resp.status_code == 422
