"""FinShield application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized configuration using pydantic-settings."""

    APP_NAME: str = "FinShield"
    APP_ENV: str = "development"
    LOG_LEVEL: str = "INFO"
    API_PREFIX: str = "/api/v1"
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000"

    JWT_SECRET_KEY: str = "dev-only-change-this-finshield-secret-key-before-prod"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 720

    SEED_ADMIN_EMAIL: str = "admin@finshield.io"
    SEED_ADMIN_PASSWORD: str = "ChangeMeAdmin123!"
    SEED_ANALYST_EMAIL: str = "analyst@finshield.io"
    SEED_ANALYST_PASSWORD: str = "ChangeMeAnalyst123!"
    SEED_VIEWER_EMAIL: str = "viewer@finshield.io"
    SEED_VIEWER_PASSWORD: str = "ChangeMeViewer123!"

    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_DB: str = "finshield"
    POSTGRES_USER: str = "finshield"
    POSTGRES_PASSWORD: str = "finshield_dev_pass"
    DATABASE_URL: str = "postgresql+psycopg2://finshield:finshield_dev_pass@localhost:5432/finshield"

    KAFKA_BOOTSTRAP_SERVERS: str = "localhost:9092"
    KAFKA_TOPIC_RAW: str = "finshield.transactions.raw"
    KAFKA_TOPIC_DLQ: str = "finshield.transactions.dlq"
    KAFKA_TOPIC_ALERTS: str = "finshield.alerts.generated"
    KAFKA_CONSUMER_GROUP: str = "finshield-fraud-scorer"
    KAFKA_ENABLED: bool = False

    MODEL_ARTIFACTS_DIR: str = "./models/artifacts"
    ALERT_RISK_THRESHOLD: float = 40.0
    HIGH_RISK_THRESHOLD: float = 70.0

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def artifacts_path(self) -> Path:
        path = Path(self.MODEL_ARTIFACTS_DIR)
        path.mkdir(parents=True, exist_ok=True)
        return path


@lru_cache()
def get_settings() -> Settings:
    return Settings()
