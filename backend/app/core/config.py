from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    APP_NAME: str = "IncidentNexus"
    APP_VERSION: str = "1.1.0"
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://incidentnexus:incidentnexus@postgres:5432/incidentnexus"
    DATABASE_SYNC_URL: str = "postgresql+psycopg2://incidentnexus:incidentnexus@postgres:5432/incidentnexus"

    # Auth & Security (override in production via env)
    JWT_SECRET_KEY: str = "dev-only-change-me-in-production-32chars"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 480
    WEBHOOK_SECRET: str = "dev-webhook-secret-change-in-prod"
    WEBHOOK_MAX_SKEW_SECONDS: int = 300
    MAX_WEBHOOK_BYTES: int = 262144  # 256 KB

    # Rate Limiting
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_LOGIN_PER_MIN: int = 60
    RATE_LIMIT_WEBHOOK_PER_MIN: int = 120

    # CORS
    CORS_ORIGINS: str = "http://localhost:8090,http://127.0.0.1:8090,http://localhost:5173,http://localhost:3000"

    # Attachments
    UPLOAD_DIR: str = "/app/uploads"
    MAX_ATTACHMENT_BYTES: int = 10 * 1024 * 1024  # 10 MB

    # SMTP / Mailpit
    SMTP_HOST: str = "mailpit"
    SMTP_PORT: int = 1025
    SMTP_FROM: str = "soc-alerts@incidentnexus.dev"
    SMTP_USE_TLS: bool = False

    # Background Workers
    SLA_CHECK_INTERVAL_SECONDS: int = 10
    OUTBOX_POLL_INTERVAL_SECONDS: int = 5
    OUTBOX_MAX_ATTEMPTS: int = 5
    ENABLE_WORKERS: bool = True

    # Seed
    AUTO_SEED_DEMO: bool = True

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
