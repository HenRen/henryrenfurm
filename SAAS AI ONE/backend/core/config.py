from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    All configuration is read from environment variables.
    Matches the variables defined in .env.example.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Supabase ────────────────────────────────────────────────
    supabase_url: str
    supabase_service_role_key: str
    # JWT secret from Supabase dashboard → Settings → API → JWT Secret
    jwt_secret: str

    # ── App ────────────────────────────────────────────────────
    environment: str = "development"
    next_public_app_url: str = "http://localhost:3000"

    # Extra CORS origins as a comma-separated string.
    # Use this to allow Vercel Preview URLs:
    #   ALLOWED_ORIGINS_EXTRA=https://ai-one-git-main-acme.vercel.app
    allowed_origins_extra: str = ""

    # ── Module 1A: Credential encryption ──────────────────────
    # Generate: python -c "import os,base64; print(base64.b64encode(os.urandom(32)).decode())"
    credentials_encryption_key: str = ""

    # ── Ollama (used in Module 1A) ─────────────────────────────
    # URL of the Ollama service — defaults to localhost for development
    ollama_base_url: str = "http://localhost:11434"
    # Default models
    ollama_llm_model: str = "llama3.2:8b"
    ollama_embed_model: str = "nomic-embed-text"

    # ── OpenAI (used in Module 1/2) ────────────────────────────
    openai_api_key: str = ""

    # ── Stripe (used in Module 0.4) ────────────────────────────
    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""
    stripe_price_id_starter: str = ""
    stripe_price_id_pro: str = ""

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def allowed_origins(self) -> List[str]:
        if self.is_production:
            base = [self.next_public_app_url]
        else:
            base = [
                "http://localhost:3000",
                "http://127.0.0.1:3000",
            ]
        if self.allowed_origins_extra:
            extras = [o.strip() for o in self.allowed_origins_extra.split(",") if o.strip()]
            base.extend(extras)
        return base


@lru_cache
def get_settings() -> Settings:
    """Cached settings instance — loaded once at startup."""
    return Settings()
