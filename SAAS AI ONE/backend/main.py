from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.router import api_router
from core.config import get_settings

settings = get_settings()

app = FastAPI(
    title="AI ONE API",
    description="Backend API voor het AI ONE SaaS platform.",
    version="0.1.0",
    # Disable Swagger UI and ReDoc in production
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None if settings.is_production else "/redoc",
)

# ── CORS ────────────────────────────────────────────────────────
# Only allow requests from the frontend origin.
# In development: localhost:3000.
# In production: the Vercel domain from NEXT_PUBLIC_APP_URL.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

# ── Routes ──────────────────────────────────────────────────────
app.include_router(api_router)
