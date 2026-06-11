from functools import lru_cache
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
    def allowed_origins(self) -> list[str]:
        if self.is_production:
            return [self.next_public_app_url]
        return [
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ]


@lru_cache
def get_settings() -> Settings:
    """Cached settings instance — loaded once at startup."""
    return Settings()
