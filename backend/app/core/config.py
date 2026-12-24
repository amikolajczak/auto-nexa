from functools import lru_cache
from typing import Literal, Self

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Known placeholder values shipped in code and .env.example; never acceptable in production.
_DEV_SECRET = "dev-only-insecure-secret-change-me"  # >= 32 bytes so HS256 does not warn in development
_PLACEHOLDER_SECRETS = {_DEV_SECRET, "dev-secret-change-me", "change-me-to-a-long-random-string"}
_MIN_SECRET_LENGTH = 32
DEFAULT_DEMO_PASSWORD = "demo12345"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        # Validation errors are printed at startup; never echo secrets (keys, SMTP password) into logs.
        hide_input_in_errors=True,
    )

    app_env: Literal["development", "production"] = "development"
    # json: one JSON object per line (production, log shipping) | console: readable dev output
    log_format: Literal["json", "console"] = "json"
    # When true: registration auto-verifies email (no confirmation required)
    demo_mode: bool = True
    # Password of the seeded demo@example.com account. The default is published in the README
    # for local use; the seed refuses it in production (app.services.demo_account).
    demo_password: str = DEFAULT_DEMO_PASSWORD
    secret_key: str = _DEV_SECRET
    access_token_expire_minutes: int = 1440
    # Vite dev server (5173) and the production nginx image (8080); nothing serves on 3000.
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8080,http://127.0.0.1:8080"

    database_url: str = "postgresql+psycopg://autocopilot:autocopilot@localhost:5432/autocopilot"
    redis_url: str = "redis://localhost:6379/0"

    # local (default) | s3 (MinIO/AWS when available)
    storage_backend: str = "local"
    local_storage_dir: str = "/data/uploads"
    api_public_url: str = "http://localhost:8000"

    s3_endpoint_url: str = "http://localhost:9000"
    s3_public_endpoint_url: str = "http://localhost:9000"
    s3_access_key: str = "minioadmin"
    s3_secret_key: str = "minioadmin"
    s3_bucket: str = "listings"
    s3_region: str = "us-east-1"
    s3_presign_expire_seconds: int = 3600

    anthropic_api_key: str = ""
    # One model for routing, extraction and answers; chosen by measurement (eval/copilot.py).
    copilot_model: str = "claude-haiku-5-5"
    # Seconds per request attempt; the SDK retries timeouts and 429/5xx up to anthropic_max_retries.
    anthropic_timeout_seconds: float = 30.0
    anthropic_max_retries: int = 2

    # hash (tests, no meaning) | local (fastembed, offline) | api (OpenAI-compatible endpoint)
    # vector | hybrid | fulltext. Vector-only won on the eval set; hybrid made results worse (ADR 0007).
    retrieval_mode: Literal["vector", "hybrid", "fulltext"] = "vector"
    # Override the model's calibrated relevance cut-off (cosine distance); unset = model default.
    retrieval_max_distance: float | None = None
    # Default model chosen by measurement (eval/retrieval.py, ADR 0006).
    embedding_provider: Literal["hash", "local", "api"] = "local"
    embedding_local_model: str = "intfloat/multilingual-e5-large"
    # Where local models are downloaded; a persistent volume in Docker. Empty = fastembed default.
    embedding_cache_dir: str = ""
    # Used by the api provider (and to size hash vectors). Must equal the migrated column
    # dimension (1024); startup refuses to run otherwise.
    embedding_api_key: str = ""
    embedding_base_url: str = "https://api.openai.com/v1"
    embedding_model: str = "text-embedding-3-small"
    embedding_dims: int = 1024

    copilot_rate_limit_per_minute: int = 20
    knowledge_dir: str = "/app/knowledge"
    max_images_per_listing: int = 5
    max_image_bytes: int = 1_000_000
    allowed_image_types: str = "image/jpeg,image/png,image/webp"

    # Frontend base URL (links in verification / reset emails)
    web_public_url: str = "http://localhost:5173"

    # SMTP — leave smtp_host empty to log emails to console (dev)
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "noreply@auto-nexa.local"
    smtp_use_tls: bool = True

    @model_validator(mode="after")
    def _refuse_unsafe_production_config(self) -> Self:
        """Fail at startup rather than run production with development defaults."""
        if self.app_env == "development":
            return self
        problems = []
        if self.secret_key in _PLACEHOLDER_SECRETS or len(self.secret_key) < _MIN_SECRET_LENGTH:
            problems.append(
                f"SECRET_KEY must be a random value of at least {_MIN_SECRET_LENGTH} characters "
                '(e.g. python -c "import secrets; print(secrets.token_urlsafe(48))")'
            )
        if not self.demo_mode and not self.smtp_host:
            problems.append("SMTP_HOST is required when DEMO_MODE=false; verification links cannot reach users")
        if problems:
            raise ValueError(f"Unsafe configuration for APP_ENV={self.app_env}: " + "; ".join(problems))
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def allowed_image_type_list(self) -> list[str]:
        return [t.strip() for t in self.allowed_image_types.split(",") if t.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
