"""Application configuration, environment-driven (12-factor)."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent          # backend/app
BACKEND_DIR = BASE_DIR.parent                        # backend
PROJECT_ROOT = BACKEND_DIR.parent                    # repo root
DATA_DIR = BASE_DIR / "data"                         # bundled config JSON


class Settings(BaseSettings):
    """Runtime settings. Override any field via environment variables."""

    model_config = SettingsConfigDict(env_prefix="SENTINEL_", env_file=".env", extra="ignore")

    app_name: str = "Sentinel"
    environment: str = "development"
    debug: bool = True

    # Storage ---------------------------------------------------------------
    # Local filesystem by default; swap STORAGE_BACKEND=s3 in production.
    storage_backend: str = "local"
    storage_dir: Path = BACKEND_DIR / "storage"

    # Database --------------------------------------------------------------
    # SQLite for zero-config dev; set a Postgres URL in production.
    database_url: str = ""  # resolved in property below if empty

    # Processing ------------------------------------------------------------
    default_chunk_size: int = 50_000        # rows per output chunk
    max_upload_mb: int = 100                # guardrail for uploads
    max_preview_issues: int = 500           # issues returned to the UI per job
    sample_rows_for_preview: int = 20

    # Frontend --------------------------------------------------------------
    frontend_dir: Path = PROJECT_ROOT / "frontend"
    cors_origins: str = "*"

    @property
    def resolved_database_url(self) -> str:
        if self.database_url:
            return self.database_url
        db_path = (self.storage_dir / "sentinel.db").as_posix()
        return f"sqlite:///{db_path}"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    return settings


settings = get_settings()
