"""Application settings, loaded from environment variables (see .env.example)."""
from functools import lru_cache
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_SECRET = "dev-only-insecure-secret-change-me"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    env: Literal["development", "production", "test"] = "development"
    database_url: str  # required, e.g. postgresql+psycopg://user:password@localhost:5432/careerpilot (see .env.example)
    secret_key: str = DEV_SECRET
    access_token_minutes: int = 480
    cookie_secure: bool = False
    cors_origins: str = "http://localhost:5173"

    embedding_provider: Literal["local", "openai"] = "local"
    embedding_dim: int = 384
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_embedding_model: str = "text-embedding-3-small"

    llm_provider: Literal["none", "anthropic", "openai"] = "none"
    llm_model: str = ""
    anthropic_api_key: str = ""
    anthropic_base_url: str = "https://api.anthropic.com"

    max_upload_mb: int = 5

    @field_validator("cors_origins")
    @classmethod
    def _strip(cls, v: str) -> str:
        return v.strip()

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    def assert_safe(self) -> None:
        if self.env == "production" and (self.secret_key == DEV_SECRET or len(self.secret_key) < 32):
            raise RuntimeError("SECRET_KEY must be set to a random string of 32+ characters in production.")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
