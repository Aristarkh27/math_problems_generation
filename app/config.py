"""Settings read from environment variables (or a local .env file)."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    database_url: str
    # No default on purpose: the service must not start with a known secret.
    jwt_secret: SecretStr = Field(min_length=32)
    jwt_expire_minutes: int = Field(default=60, gt=0)
    admin_username: str = "admin"
    admin_password: SecretStr = Field(min_length=8)
    artifacts_dir: Path = Path("artifacts")


@lru_cache
def get_settings() -> Settings:
    return Settings()
