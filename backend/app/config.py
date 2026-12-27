"""KaryaTrace backend configuration loaded from environment variables."""

from __future__ import annotations

import secrets
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


def _load_or_create_dev_secret() -> str:
    """Provide a persistent local-only random secret in development when env var is unset."""
    secret_path = BACKEND_DIR / ".dev_secret"
    if secret_path.exists():
        content = secret_path.read_text(encoding="utf-8").strip()
        if len(content) >= 32:
            return content
    generated = secrets.token_urlsafe(48)
    try:
        secret_path.write_text(generated, encoding="utf-8")
    except OSError:
        pass
    return generated


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "KaryaTrace"
    APP_ENV: str = "development"
    DEBUG: bool = False

    HOST: str = "127.0.0.1"
    PORT: int = 8271
    FRONTEND_URL: str = "http://127.0.0.1:5271"
    CORS_ORIGINS: str = "http://127.0.0.1:5271,http://localhost:5271"

    SECRET_KEY: str = ""
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 720

    DATABASE_URL: str = f"sqlite:///{(BACKEND_DIR / 'karyatrace.db').as_posix()}"

    STORAGE_BACKEND: str = "local"
    UPLOAD_DIR: str = str(BACKEND_DIR / "uploads")
    MAX_UPLOAD_MB: int = 8

    SEED_DEMO_DATA: bool = True
    DEMO_ADMIN_EMAIL: str = "rajesh@apexprecision.in"
    DEMO_ADMIN_PASSWORD: str = ""
    DEMO_STAFF_EMAIL: str = "priya@apexprecision.in"
    DEMO_STAFF_PASSWORD: str = ""

    LOG_LEVEL: str = "INFO"

    # Phase 2 AI/ML Configuration (optional external keys/models; safe local fallbacks used when unset)
    YOLO_MODEL_PATH: str = ""
    AI_LLM_API_KEY: str = ""
    AI_LLM_MODEL: str = "gpt-4o-mini"

    def resolved_secret_key(self) -> str:
        if self.SECRET_KEY and self.SECRET_KEY != "CHANGE_ME_TO_A_SECURE_RANDOM_KEY":
            return self.SECRET_KEY
        if self.APP_ENV.lower() == "production":
            raise RuntimeError("SECRET_KEY must be set via environment variable in production.")
        return _load_or_create_dev_secret()

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.MAX_UPLOAD_MB * 1024 * 1024


settings = Settings()
