import os
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent


def _default_upload_dir() -> str:
    if os.environ.get("VERCEL"):
        tmp_dir = Path("/tmp/memora_uploads")
        tmp_dir.mkdir(parents=True, exist_ok=True)
        return str(tmp_dir)
    candidate = BASE_DIR / "uploads"
    try:
        candidate.mkdir(parents=True, exist_ok=True)
        return str(candidate)
    except OSError:
        tmp_dir = Path("/tmp/memora_uploads")
        tmp_dir.mkdir(parents=True, exist_ok=True)
        return str(tmp_dir)


def _default_database_url() -> str:
    for env_key in ("DATABASE_URL", "POSTGRES_URL", "POSTGRES_PRISMA_URL"):
        val = (os.environ.get(env_key) or "").strip()
        if val:
            return val
    if os.environ.get("VERCEL"):
        return "sqlite:////tmp/memora_ai.db"
    return f"sqlite:///{(BASE_DIR / 'memora_ai.db').as_posix()}"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "MEMORA AI"
    SECRET_KEY: str = "memora-ai-dev-secret-key-change-in-production-9f8a7b6c"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days
    DATABASE_URL: str = _default_database_url()

    LLM_PROVIDER: str = "none"
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.0-flash"

    UPLOAD_DIR: str = _default_upload_dir()
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"
    CORS_ORIGIN_REGEX: str = r"https://.*\.vercel\.app"

    @property
    def normalized_database_url(self) -> str:
        url = (self.DATABASE_URL or "").strip()
        if url.startswith("postgres://"):
            return "postgresql+psycopg2://" + url[len("postgres://"):]
        if url.startswith("postgresql://") and "+psycopg2" not in url and "+psycopg" not in url:
            return "postgresql+psycopg2://" + url[len("postgresql://"):]
        return url

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def has_llm_key(self) -> bool:
        return bool(self.OPENAI_API_KEY.strip() or self.GEMINI_API_KEY.strip())


settings = Settings()
try:
    Path(settings.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
except OSError:
    settings.UPLOAD_DIR = "/tmp/memora_uploads"
    Path(settings.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
