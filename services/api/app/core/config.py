from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

Environment = Literal["local", "test", "staging", "prod"]


class Settings(BaseSettings):
    """十二要素配置：全部来自环境变量，前缀 ``APP_``。"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="APP_",
        env_nested_delimiter="__",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "campus-laundry-api"
    version: str = "1.1.0"
    env: Environment = "local"
    debug: bool = False
    api_prefix: str = "/api/v1"

    database_url: str = "postgresql+asyncpg://laundry:laundry@localhost:5432/laundry"
    db_pool_size: int = 10
    db_max_overflow: int = 5

    redis_url: str = "redis://localhost:6379/0"

    jwt_secret: str = "dev-only-secret-change-in-production"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 15
    refresh_token_days: int = 7

    pii_key: str = "dev-only-pii-key-change-in-production"

    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])
    log_level: str = "INFO"
    json_logs: bool = False

    otel_enabled: bool = False
    otel_service_name: str = "campus-laundry-api"
    otel_endpoint: str = "http://localhost:4318"

    media_root: str = "media"
    max_upload_bytes: int = 5 * 1024 * 1024

    @model_validator(mode="after")
    def _guard_production(self) -> Settings:
        if self.env == "prod":
            if self.debug:
                raise ValueError("debug must be disabled in production")
            if "dev-only" in self.jwt_secret or len(self.jwt_secret) < 32:
                raise ValueError("JWT_SECRET must be a strong secret (>=32 chars) in production")
            if "dev-only" in self.pii_key or len(self.pii_key) < 32:
                raise ValueError("PII_KEY must be a strong secret (>=32 chars) in production")
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
