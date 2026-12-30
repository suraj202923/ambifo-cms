from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_SIGNING_KEY = "replace-with-at-least-32-random-bytes-local-dev-only"
FORBIDDEN_SCOPES = frozenset({"Calendars.ReadWrite", "Mail.Send"})
WEAK_DATABASE_MARKERS = ("StrongPassword123", "change-me-in-production")
DEFAULT_OAUTH_SCOPES = [
    "openid",
    "profile",
    "User.Read",
    "offline_access",
    "Calendars.Read",
    "OnlineMeetings.Read",
    "OnlineMeetingTranscript.Read.All",
]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="ASSISTONE_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    environment: Literal["local", "staging", "production"] = "local"
    database_url: str = "sqlite+pysqlite:///./assistone_local.db"
    log_level: str = "INFO"
    log_json: bool = True
    allowed_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])
    service_signing_key: SecretStr = Field(default=SecretStr(DEFAULT_SIGNING_KEY))

    oauth_authority: str = "https://login.microsoftonline.com/common"
    oauth_client_id: str = ""
    oauth_client_secret: SecretStr | None = None
    oauth_redirect_uri: str = "http://localhost:8000/api/v1/connections/microsoft/callback"
    oauth_scopes: list[str] = Field(default_factory=lambda: list(DEFAULT_OAUTH_SCOPES))
    oauth_state_ttl_seconds: int = Field(default=600, ge=60, le=3600)
    ui_redirect_url: str = "http://localhost:8000/ui/connection"
    graph_base_url: str = "https://graph.microsoft.com/v1.0"
    graph_max_retries: int = Field(default=5, ge=1, le=10)

    token_encryption_key: SecretStr | None = None
    crm_service_url: str = ""
    crm_service_signing_key: SecretStr | None = None
    service_jwt_ttl_seconds: int = Field(default=300, ge=30, le=600)
    service_jwt_clock_skew_seconds: int = Field(default=30, ge=0, le=120)

    capture_window_hours: int = Field(default=48, ge=1, le=1440)
    calendar_lookback_hours: int = Field(default=48, ge=1, le=720)
    calendar_window_days: int = Field(default=14, ge=1, le=60)
    capture_poll_interval_seconds: int = Field(default=120, ge=10, le=3600)
    capture_max_attempts: int = Field(default=8, ge=1, le=50)
    capture_retry_base_seconds: int = Field(default=30, ge=5, le=3600)
    capture_batch_size: int = Field(default=25, ge=1, le=200)
    consent_notice_version: str = "assistone-capture-notice-v1"
    retention_days: int = Field(default=365, ge=1)
    audit_retention_days: int = Field(default=400, ge=1)

    llm_provider: str | None = None

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, value: str) -> str:
        normalized = value.upper()
        if normalized not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ValueError("Invalid log level")
        return normalized

    @model_validator(mode="after")
    def validate_security_posture(self) -> "Settings":
        forbidden = FORBIDDEN_SCOPES.intersection(set(self.oauth_scopes))
        if forbidden:
            raise ValueError(f"Forbidden Microsoft Graph scopes requested: {sorted(forbidden)}")
        if self.environment != "local":
            signing_key = self.service_signing_key.get_secret_value()
            if signing_key == DEFAULT_SIGNING_KEY or len(signing_key) < 32:
                raise ValueError("Non-local environments require a high-entropy service signing key")
            if self.database_url.startswith("sqlite"):
                raise ValueError("Non-local environments require PostgreSQL")
            if any(marker in self.database_url for marker in WEAK_DATABASE_MARKERS):
                raise ValueError("Non-local environments reject weak default database credentials")
            if not self.token_encryption_key:
                raise ValueError("Non-local environments require a dedicated token encryption key")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
