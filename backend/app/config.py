"""Application configuration loaded from environment / .env file."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/ directory — all runtime artifacts (db, uploads, chroma) live here
BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    anthropic_api_key: str = ""
    llm_model: str = "claude-sonnet-4-6"
    demo_mode: bool = False

    database_url: str = f"sqlite+aiosqlite:///{(BASE_DIR / 'alaw.db').as_posix()}"
    chroma_dir: str = str(BASE_DIR / "chroma_db")
    upload_dir: str = str(BASE_DIR / "uploads")
    generated_dir: str = str(BASE_DIR / "generated")

    embedding_model: str = "paraphrase-multilingual-mpnet-base-v2"
    demo_package_dir: str = str(BASE_DIR.parent / "examples" / "demo_package")
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    max_upload_mb: int = 20

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
