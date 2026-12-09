"""Application configuration loaded from environment variables and .env."""

from functools import lru_cache
import json
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Runtime settings sourced from .env / environment variables."""

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = Field(default="Coaching Enquiry & Status Tracker API")
    app_env: Literal["development", "test", "production"] = Field(default="development")
    api_host: str = Field(default="127.0.0.1")
    api_port: int = Field(default=8000, ge=1, le=65535)
    turso_database_url: str = Field(...)
    turso_auth_token: SecretStr | None = Field(default=None)
    turso_timeout_seconds: float = Field(default=10.0, gt=0.0, le=60.0)
    cors_origins: str = Field(default="http://localhost:5173,http://127.0.0.1:5173")
    frontend_dist_dir: str | None = Field(default=None)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = Field(default="INFO")

    @field_validator("turso_auth_token", "frontend_dist_dir", mode="before")
    @classmethod
    def blank_optional_to_none(cls, value: object) -> object:
        """Treat blank optional string values as unset."""
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("turso_database_url")
    @classmethod
    def validate_turso_url(cls, value: str) -> str:
        """Ensure Turso URL is non-empty and uses a supported scheme."""
        cleaned = value.strip().rstrip("/")
        if not cleaned.startswith(("libsql://", "https://", "http://")):
            raise ValueError("TURSO_DATABASE_URL must start with libsql://, https://, or http://")
        return cleaned

    @model_validator(mode="after")
    def validate_turso_credentials(self) -> "Settings":
        """Require an auth token for remote libsql:// or https:// Turso databases."""
        if self.turso_database_url.startswith(("libsql://", "https://")):
            token = self.turso_auth_token.get_secret_value().strip() if self.turso_auth_token else ""
            if not token:
                raise ValueError(
                    "TURSO_AUTH_TOKEN is required when TURSO_DATABASE_URL points to Turso Cloud"
                )
        return self

    @property
    def turso_http_url(self) -> str:
        """Convert libsql:// URLs to https:// for Turso's Hrana HTTP pipeline API."""
        if self.turso_database_url.startswith("libsql://"):
            return "https://" + self.turso_database_url[len("libsql://") :]
        return self.turso_database_url

    @property
    def cors_origin_list(self) -> list[str]:
        """Parse comma-separated or JSON-array CORS origins safely."""
        raw = self.cors_origins.strip()
        if not raw:
            return []
        if raw.startswith("["):
            parsed = json.loads(raw)
            return [str(item).strip().rstrip("/") for item in parsed if str(item).strip()]
        return [origin.strip().rstrip("/") for origin in raw.split(",") if origin.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
