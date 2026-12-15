from typing import ClassVar

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    ENVIRONMENT: str = "development"
    DATABASE_URL: str = (
        "postgresql+asyncpg://postgres:postgres@localhost:5432/observability"
    )

    OPENAI_API_KEY: str = "mock-openai-key"
    OPENAI_API_BASE: str = "https://api.openai.com/v1"
    OLLAMA_API_BASE: str = "http://localhost:11434"
    JWT_SECRET_KEY: str = (
        "dev-insecure-jwt-secret-key-change-in-production-min-32-chars"
    )
    ADMIN_SECRET_KEY: str = ""
    SSL_CA_CERT: str | None = None

    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    SENTRY_DSN: str = ""
    SENDGRID_API_KEY: str = ""
    SENDGRID_FROM_EMAIL: str = "noreply@company.com"
    CORS_ORIGINS: str = (
        "https://llm-observability-pipeline-ten.vercel.app,"
        "https://llm-observability-pipeline.vercel.app,"
        "http://localhost:5173,"
        "http://localhost:3000"
    )

    KNOWN_INSECURE_SECRETS: ClassVar[list[str]] = [
        "3aef6678ab22cd4f11f43a992bc80918731558291a1a5b827e8a939f8df2d2b5",
        "udf4bnq4AkLR4GdLIdvTSINHqEszNpfnV4Kaw2dI9Cu",
        "your-jwt-secret-key-here",
        "dev-insecure-jwt-secret-key-change-in-production-min-32-chars",
        "secret",
        "changeme",
        "password",
        "admin",
    ]

    @model_validator(mode="after")
    def validate_production_security(self) -> "Settings":
        if self.ENVIRONMENT.lower() == "production":
            # 1. Enforce strict, high-entropy JWT secret in production
            if not self.JWT_SECRET_KEY or len(self.JWT_SECRET_KEY) < 32:
                raise ValueError(
                    "Production JWT_SECRET_KEY must be set and contain at least 32 characters (256-bit entropy)."
                )
            if self.JWT_SECRET_KEY in self.KNOWN_INSECURE_SECRETS:
                raise ValueError(
                    "Production JWT_SECRET_KEY cannot use a known default or placeholder value."
                )

            # 2. Prevent insecure administrative secret fallbacks in production
            if self.ADMIN_SECRET_KEY:
                if self.ADMIN_SECRET_KEY in [
                    "seed-secret-2024",
                    "admin",
                    "secret",
                    "default",
                ]:
                    raise ValueError(
                        "Production ADMIN_SECRET_KEY cannot use known default/placeholder values."
                    )
                if len(self.ADMIN_SECRET_KEY) < 16:
                    raise ValueError(
                        "Production ADMIN_SECRET_KEY must be at least 16 characters in length."
                    )

        return self

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )


settings = Settings()
