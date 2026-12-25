"""Application settings, loaded from environment variables (and ``backend/.env``).

Every integration is optional and switches itself off when its keys are missing, so the
app runs end to end on free tiers with nothing but a database URL.
"""

from __future__ import annotations

import os
import secrets
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]

_DEV_SECRET = "dev-insecure-" + secrets.token_hex(16)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- App -----------------------------------------------------------------------------
    environment: Literal["development", "test", "production"] = "development"
    app_name: str = "Scanify"
    api_prefix: str = "/api/v1"
    log_level: str = "INFO"
    log_json: bool | None = None  # defaults to True in production

    # --- Security ------------------------------------------------------------------------
    secret_key: str = Field(default=_DEV_SECRET, validation_alias=AliasChoices("SECRET_KEY", "JWT_SECRET"))
    access_token_ttl_minutes: int = 15
    refresh_token_ttl_days: int = 30
    password_reset_ttl_minutes: int = 60
    # Comma-separated in the environment: "https://scanify.vercel.app,http://localhost:5173".
    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    frontend_url: str = "http://localhost:5173"
    # Set to "none" only if the frontend is served from a different site *without* a proxy.
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    # Number of reverse proxies in front of the API that append to X-Forwarded-For.
    forwarded_proxy_hops: int = 0

    # --- Database ------------------------------------------------------------------------
    database_url: str = f"sqlite+aiosqlite:///{(BASE_DIR / 'scanify.db').as_posix()}"
    db_echo: bool = False
    auto_migrate: bool = True  # run Alembic migrations on startup

    # --- OCR -----------------------------------------------------------------------------
    tesseract_cmd: str | None = Field(default=None, validation_alias=AliasChoices("TESSERACT_CMD", "TESSERACT_PATH"))
    ocr_languages: str = "eng"
    ocr_timeout_seconds: int = 25
    ocr_max_concurrency: int = 2
    max_upload_mb: int = 8
    max_text_chars: int = 12_000

    # --- LLM (any OpenAI-compatible API; OpenRouter by default) ---------------------------
    llm_api_key: str | None = Field(default=None, validation_alias=AliasChoices("LLM_API_KEY", "OPENROUTER_API_KEY"))
    llm_base_url: str = Field(
        default="https://openrouter.ai/api/v1",
        validation_alias=AliasChoices("LLM_BASE_URL", "OPENROUTER_BASE_URL"),
    )
    llm_model: str = Field(
        default="nvidia/nemotron-3.5-lightning:free,google/gemma-4-31b-it:free,z-ai/glm-5.3:free",
        validation_alias=AliasChoices("LLM_MODEL", "OPENROUTER_MODEL"),
    )
    llm_timeout_seconds: float = Field(
        default=20, validation_alias=AliasChoices("LLM_TIMEOUT_SECONDS", "OPENROUTER_TIMEOUT_SECONDS")
    )
    llm_cooldown_seconds: int = Field(
        default=120,
        validation_alias=AliasChoices("LLM_COOLDOWN_SECONDS", "OPENROUTER_QUOTA_COOLDOWN_SECONDS"),
    )

    # --- Plans & limits ------------------------------------------------------------------
    free_monthly_scans: int = 30
    pro_monthly_scans: int = 1000
    public_demo_scans_per_hour: int = 8
    login_attempts_per_minute: int = 10

    # --- Billing (optional; Stripe) -------------------------------------------------------
    stripe_secret_key: str | None = None
    stripe_webhook_secret: str | None = None
    stripe_price_pro_monthly: str | None = None

    # --- Email (optional; any SMTP, e.g. Gmail app password / Brevo / Resend free tier) ---
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_use_tls: bool = True
    email_from: str = "Scanify <no-reply@scanify.app>"

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip().startswith("["):
            return [v.strip() for v in value.split(",") if v.strip()]
        return value

    @field_validator("database_url")
    @classmethod
    def _async_driver(cls, value: str) -> str:
        # Hosted Postgres providers (Neon, Supabase, Render) hand out sync URLs.
        if value.startswith("postgres://"):
            value = "postgresql://" + value.removeprefix("postgres://")
        if value.startswith("postgresql://"):
            value = "postgresql+asyncpg://" + value.removeprefix("postgresql://")
        if value.startswith("sqlite://") and "+aiosqlite" not in value:
            value = value.replace("sqlite://", "sqlite+aiosqlite://", 1)
        return value

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def json_logs(self) -> bool:
        return self.is_production if self.log_json is None else self.log_json

    @property
    def llm_enabled(self) -> bool:
        return bool(self.llm_api_key and self.llm_models)

    @property
    def llm_models(self) -> list[str]:
        return [m.strip() for m in self.llm_model.split(",") if m.strip()]

    @property
    def stripe_enabled(self) -> bool:
        return bool(self.stripe_secret_key and self.stripe_price_pro_monthly)

    @property
    def email_enabled(self) -> bool:
        return bool(self.smtp_host)

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    def validate_for_production(self) -> None:
        if not self.is_production:
            return
        if self.secret_key.startswith("dev-insecure-") or len(self.secret_key) < 32:
            raise RuntimeError("SECRET_KEY must be set to a random value of at least 32 characters in production.")


@lru_cache
def get_settings() -> Settings:
    # Tests must never pick up a developer's real keys from backend/.env.
    settings = Settings(_env_file=None) if os.getenv("ENVIRONMENT") == "test" else Settings()
    settings.validate_for_production()
    return settings
