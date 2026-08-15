"""Application configuration loaded from environment variables / .env file.

No secrets are hardcoded here - everything is sourced from the environment,
with safe defaults for local development only.
"""
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration for the scraping service."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    user_agent: str = Field(
        default="JobMarketIntelBot/1.0 (+https://github.com/your-org/job-market-intel)",
        validation_alias="USER_AGENT",
    )
    request_timeout: int = Field(default=15, ge=1, validation_alias="REQUEST_TIMEOUT")
    max_retries: int = Field(default=3, ge=0, validation_alias="MAX_RETRIES")
    log_level: str = Field(default="INFO", validation_alias="LOG_LEVEL")
    storage_root: Path = Field(default=Path("storage/raw"), validation_alias="STORAGE_ROOT")
    max_workers: int = Field(default=5, ge=1, validation_alias="MAX_WORKERS")
    max_response_bytes: int = Field(default=20 * 1024 * 1024, ge=1, validation_alias="MAX_RESPONSE_BYTES")
    log_json: bool = Field(default=False, validation_alias="LOG_JSON")


@lru_cache
def get_settings() -> Settings:
    """Return a cached, process-wide Settings instance."""
    return Settings()
