"""Environment-driven application settings."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from orunly.core.constants import (
    DEFAULT_DATA_DIR,
    DEFAULT_ENV,
    DEFAULT_LOG_DIR,
    DEFAULT_LOG_LEVEL,
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="ORUNLY_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: str = DEFAULT_ENV
    log_level: str = DEFAULT_LOG_LEVEL
    log_dir: Path = Path(DEFAULT_LOG_DIR)
    data_dir: Path = Path(DEFAULT_DATA_DIR)
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])
    database_url: str = ""

    llm_provider: str = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash-lite"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2"

    imap_host: str = ""
    imap_user: str = ""
    imap_password: str = ""
    imap_folder: str = "INBOX"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
