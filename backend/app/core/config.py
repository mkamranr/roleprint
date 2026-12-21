"""Application settings loaded from environment variables."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_INSECURE_DEFAULTS = {"", "change-me", "replace-with-long-random-secret", "replace-with-independent-encryption-key"}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    app_name: str = "Roleprint"
    app_version: str = "0.1.0"
    app_secret_key: str = "dev-insecure-secret-key-change-me-0000000000"
    app_encryption_key: str = "dev-insecure-encryption-key-change-me-00000"
    public_base_url: str = "http://localhost:5173"

    database_url: str = "sqlite:///./data/roleprint.db"
    storage_root: Path = Path("./data")

    queue_enabled: bool = False
    redis_url: str = "redis://redis:6379/0"

    session_ttl_hours: int = 24 * 14
    cookie_secure: bool = False
    session_cookie_name: str = "rp_session"
    csrf_cookie_name: str = "rp_csrf"

    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from_address: str = ""

    ai_enabled: bool = False

    max_upload_mb: int = 5
    import_max_pdf_pages: int = 10
    import_rate_per_minute: int = 3
    login_rate_limit_per_minute: int = 10
    cors_origins: list[str] = Field(default_factory=list)

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @model_validator(mode="after")
    def _validate_production(self) -> "Settings":
        if self.is_production:
            problems = []
            if self.app_secret_key in _INSECURE_DEFAULTS or "insecure" in self.app_secret_key:
                problems.append("APP_SECRET_KEY must be set to a strong random value")
            if self.app_encryption_key in _INSECURE_DEFAULTS or "insecure" in self.app_encryption_key:
                problems.append("APP_ENCRYPTION_KEY must be set to a strong random value")
            if len(self.app_secret_key) < 32:
                problems.append("APP_SECRET_KEY must be at least 32 characters")
            if problems:
                raise ValueError("Invalid production configuration: " + "; ".join(problems))
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
