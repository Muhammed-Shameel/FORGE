from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

# Project root is three levels up from backend/app/core/config.py
PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_ENV_FILE = PROJECT_ROOT / ".env"


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env file.

    Sensitive values like `gemini_api_key` must never be serialized to the frontend.
    """

    model_config = SettingsConfigDict(
        env_file=str(DEFAULT_ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "FORGE"
    app_version: str = "0.1.0"

    # Gemini API configuration
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    gemini_timeout_seconds: int = 30

    # Database
    database_url: str = "sqlite:///./forge.db"

    # Logging & CORS
    log_level: str = "INFO"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Context window budget & token-efficient retrieval limits
    mentor_recent_history_limit: int = 8
    context_max_memory_events: int = 5
    context_max_historical_messages: int = 6
    context_max_chars: int = 6000
    context_max_summary_chars: int = 800

    # Local-first engineering workspace & editor integration
    forge_workspace_dir: str = str(PROJECT_ROOT / "FORGE_WORKSPACE")
    vscode_path: str = ""
    test_execution_timeout_seconds: int = 20

    @property
    def is_gemini_configured(self) -> bool:
        """Return True if a non-empty Gemini API key is present."""
        return bool(self.gemini_api_key and self.gemini_api_key.strip())

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse comma-separated CORS origins into a clean list."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
