from fastapi import APIRouter

from api.admin_monitoring import router as admin_monitoring_router
from api.billing import router as billing_router
from api.kennisbank import router as kennisbank_router
from api.workflows import router as workflows_router
from api.offerte import router as offerte_router
from api.fb import router as fb_router
from api.chat import router as chat_router
from api.conversations import router as conversations_router
from api.health import router as health_router
from api.ollama_health import router as ollama_health_router
from api.sync_api import router as sync_router
from api.systemen import router as systemen_router
from api.webhook import router as webhook_router

# Central API router — all routes live under /api/v1/
api_router = APIRouter(prefix="/api/v1")

api_router.include_router(health_router, tags=["System"])
api_router.include_router(ollama_health_router, prefix="", tags=["Ollama"])
api_router.include_router(systemen_router, prefix="", tags=["Systemen"])
api_router.include_router(sync_router, prefix="", tags=["Sync"])
api_router.include_router(billing_router, prefix="", tags=["Billing"])
api_router.include_router(webhook_router, prefix="", tags=["Billing"])
api_router.include_router(chat_router, prefix="", tags=["Chat"])
api_router.include_router(conversations_router, prefix="", tags=["Chat"])
api_router.include_router(admin_monitoring_router, prefix="", tags=["Admin"])
api_router.include_router(kennisbank_router, prefix="", tags=["Kennisbank"])
api_router.include_router(workflows_router, prefix="", tags=["Workflows"])
api_router.include_router(offerte_router, prefix="", tags=["Offerte"])
api_router.include_router(fb_router, prefix="", tags=["FB — Functioneel Beheer"])
