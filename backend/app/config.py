"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List
from urllib.parse import quote_plus
from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = Path(__file__).resolve().parents[1]
POLICIES_DIR = BACKEND_DIR / "data" / "policies"
UPLOADS_DIR = BACKEND_DIR / "data" / "uploads"
AUDIO_DIR = BACKEND_DIR / "data" / "audio"


class Settings(BaseSettings):
    """Typed configuration for HelpDesk AI."""

    model_config = SettingsConfigDict(
        env_file=(str(ROOT_DIR / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    app_name: str = "HelpDesk AI"
    app_env: str = "development"
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    auth_secret_key: str = Field(
        default="dev-only-local-helpdesk-ai-secret-change-in-prod-32chars",
        min_length=16,
    )
    token_expire_minutes: int = 480

    # Database
    database_url: str = "postgresql://postgres:postgres@127.0.0.1:5432/helpdesk_ai"
    postgres_host: str = "127.0.0.1"
    postgres_port: int = 5432
    postgres_db: str = "helpdesk_ai"
    postgres_user: str = "postgres"
    postgres_password: str = ""

    # LLM providers
    llm_provider: str = "ollama"
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_chat_model: str = "qwen2.5:3b"
    ollama_embed_model: str = "nomic-embed-text"
    llm_timeout_seconds: int = 45
    agent_max_steps: int = 8

    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"

    # Voice
    whisper_model_size: str = "base"
    whisper_device: str = "cpu"
    tts_engine: str = "local"
    tts_rate: int = 175

    # Security & Uploads
    rate_limit_requests: int = 60
    rate_limit_window_seconds: int = 60
    max_upload_size_mb: int = 10
    allowed_upload_extensions: str = ".pdf,.docx,.txt"

    @model_validator(mode="after")
    def _assemble_db_url_if_needed(self) -> "Settings":
        if self.app_env.strip().lower() in {"production", "prod"} and (
            self.auth_secret_key.strip() == type(self).model_fields["auth_secret_key"].default
            or self.auth_secret_key.strip().lower().startswith("replace-with-")
            or len(self.auth_secret_key.strip()) < 32
        ):
            raise ValueError("Set a dedicated production AUTH_SECRET_KEY of at least 32 characters.")
        placeholders = ("your_postgres_password", "REPLACE_WITH_YOUR_POSTGRES_PASSWORD")
        if self.postgres_password and self.postgres_password not in placeholders:
            if any(p in self.database_url for p in placeholders) or self.database_url.endswith(":postgres@127.0.0.1:5432/helpdesk_ai"):
                pw = quote_plus(self.postgres_password)
                usr = quote_plus(self.postgres_user)
                self.database_url = (
                    f"postgresql://{usr}:{pw}@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
                )
        return self

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def allowed_extensions_set(self) -> set[str]:
        return {ext.strip().lower() for ext in self.allowed_upload_extensions.split(",") if ext.strip()}

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    return Settings()
