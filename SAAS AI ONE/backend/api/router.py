from fastapi import APIRouter

from api.billing import router as billing_router
from api.health import router as health_router
from api.webhook import router as webhook_router

# Central API router — all routes live under /api/v1/
# Add new module routers here as they are built.
api_router = APIRouter(prefix="/api/v1")

api_router.include_router(health_router, tags=["System"])
api_router.include_router(billing_router, prefix="", tags=["Billing"])
api_router.include_router(webhook_router, prefix="", tags=["Billing"])
