from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BASE_DIR.parent


class Settings(BaseSettings):
    """Runtime configuration. Every secret/integration is environment-driven."""

    app_name: str = "PKGE"
    app_env: str = "development"
    debug: bool = False
    secret_key: str = "change-me-in-production-please-use-a-long-random-value"
    access_token_minutes: int = 60 * 24 * 7

    database_url: str = f"sqlite:///{BASE_DIR / 'data' / 'pkge.db'}"
    sql_echo: bool = False

    neo4j_uri: str | None = None
    neo4j_user: str = "neo4j"
    neo4j_password: str = "pkgepassword"
    neo4j_database: str = "neo4j"

    redis_url: str | None = None

    storage_dir: Path = BASE_DIR / "data" / "uploads"
    max_upload_mb: int = 25
    max_url_bytes: int = 8_000_000
    allowed_extensions: str = ".txt,.md,.markdown,.pdf,.docx,.html,.htm"

    background_concurrency: int = 2
    sync_processing: bool = False
    job_max_attempts: int = 3

    embedding_provider: str = "hash"  # hash | sentence-transformers
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_dim: int = 384
    embedding_batch_size: int = 16
    # Minimum cosine similarity for a semantic result. Hashing n-gram vectors
    # are lexical, so unrelated questions still share character n-grams; the
    # semantic search path additionally requires a word-level overlap for that
    # provider.
    semantic_min_score: float = 0.1

    llm_provider: str = "none"  # none | ollama | openai
    llm_model: str = "llama3.2"
    ollama_base_url: str = "http://localhost:11434"
    openai_base_url: str = "https://api.openai.com/v1"
    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"
    llm_timeout_seconds: int = 60
    assistant_max_sources: int = 8

    rate_limit_enabled: bool = True
    rate_limit_per_minute: int = 120
    auth_rate_limit_per_minute: int = 15
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    log_level: str = "INFO"

    model_config = SettingsConfigDict(
        env_file=(PROJECT_ROOT / ".env", BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    @property
    def database_uri(self) -> str:
        url = self.database_url
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql+psycopg://", 1)
        elif url.startswith("postgresql://"):
            url = url.replace("postgresql://", "postgresql+psycopg://", 1)
        return url

    @property
    def is_sqlite(self) -> bool:
        return self.database_uri.startswith("sqlite")

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def extension_set(self) -> set[str]:
        return {e.strip().lower() for e in self.allowed_extensions.split(",") if e.strip()}


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    if settings.is_sqlite:
        db_path = settings.database_uri.replace("sqlite:///", "", 1)
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    return settings


settings = get_settings()
