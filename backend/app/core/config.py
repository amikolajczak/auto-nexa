from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    # When true: registration auto-verifies email (no confirmation required)
    demo_mode: bool = True
    secret_key: str = "dev-secret-change-me"
    access_token_expire_minutes: int = 1440
    cors_origins: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:3000,http://127.0.0.1:3000"
    )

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
    anthropic_model: str = "claude-sonnet-4-6"

    embedding_api_key: str = ""
    embedding_base_url: str = "https://api.openai.com/v1"
    embedding_model: str = "text-embedding-3-small"
    embedding_dims: int = 1536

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
    smtp_from: str = "noreply@autocopilot.local"
    smtp_use_tls: bool = True

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def allowed_image_type_list(self) -> list[str]:
        return [t.strip() for t in self.allowed_image_types.split(",") if t.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
