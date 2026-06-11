from typing import Annotated

from fastapi import APIRouter, Depends

from core.config import Settings, get_settings

router = APIRouter()


@router.get("/health")
def health_check(settings: Annotated[Settings, Depends(get_settings)]) -> dict:
    """
    Public health endpoint — no authentication required.
    Used by load balancers, uptime monitors, and smoke tests.
    Returns the environment and a status indicator.
    """
    return {
        "data": {
            "status": "ok",
            "environment": settings.environment,
            "version": "0.1.0",
        },
        "meta": {"count": 1},
    }
