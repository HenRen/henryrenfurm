"""
Smoke tests for the /api/v1/health endpoint.
Run with: pytest tests/test_health.py -v
"""

import pytest
from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def test_health_returns_200():
    response = client.get("/api/v1/health")
    assert response.status_code == 200


def test_health_response_shape():
    response = client.get("/api/v1/health")
    body = response.json()
    assert "data" in body
    assert body["data"]["status"] == "ok"
    assert "environment" in body["data"]
    assert "version" in body["data"]
    assert body["meta"]["count"] == 1


def test_health_no_auth_required():
    """Health endpoint must be reachable without an Authorization header."""
    response = client.get("/api/v1/health", headers={})
    assert response.status_code == 200


def test_protected_endpoint_without_token_returns_401():
    """
    Verifies the auth dependency works — uses a non-existent protected
    route pattern to confirm 401 behaviour. Real protected routes are
    tested in their own test files (WBS 0.2.2+).
    """
    from fastapi import Depends
    from fastapi.routing import APIRoute
    from core.auth import get_current_user, CurrentUser

    # Dynamically add a test-only protected route
    @app.get("/api/v1/__test_protected__", include_in_schema=False)
    def _protected(user: CurrentUser):
        return {"data": {"user": user.sub}}

    response = client.get("/api/v1/__test_protected__")
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "MISSING_TOKEN"
